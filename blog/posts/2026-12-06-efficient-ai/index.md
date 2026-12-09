---
title: 'Efficient AI를 위한 LLM Serving 전략: vLLM에서 llm-d까지'
description: KV 캐시라는 병목에서 출발해, GPU 한 장부터 클러스터 전체까지 추론 효율을 끌어올리는 3단 구조
date: 2026-12-06
categories: [llm-serving, vllm, llm-d]
---

지난 6월호에서는 **「엔터프라이즈 Private AI를 위한 Full Stack Agentic AI 전략」**을 다뤘다. 그 글에서 한 절로 짧게 지나간 대목이 있다. vLLM 추론 최적화다. PagedAttention, Continuous Batching, llm-d 분산 추론이 각각 한 줄씩 언급됐지만, 정작 그 기술들이 무엇을 어떻게 해결하는지까지는 담지 못했다.

이번 호는 그 한 절을 통째로 펼친 심화편이다. 6월호가 \"왜 Private AI인가\"라는 전략을 말했다면, 이번 호는 \"그 전략의 경제학을 실제로 가능하게 만드는 엔진은 무엇인가\"를 말한다. Private AI가 약속하는 TCO 절감은 결국 추론 엔진이 GPU를 얼마나 알뜰하게 쓰느냐에서 갈리기 때문이다.

이야기는 하나의 병목에서 출발한다. **KV 캐시**다. 그리고 이 병목을 푸는 최적화가 서로 다른 세 개의 층에서 어떻게 일어나는지 차례로 살펴본 뒤, 마지막에 그 세 층을 하나의 운영 흐름으로 잇는 Xster Enterprise(이하 Xster)와 NAAO: Red Hat AI Enterprise 솔루션 소개로 마무리한다.

## 01 The Bottleneck --- GPU를 잡아먹는 진짜 범인

GPU가 모자란 이유는 모델이 커서만이 아니다. 토큰이 늘어날수록 조용히 부풀어 오르는 KV 캐시가 있다.

6월호에서 짚었듯 AI 인프라의 핵심 과제는 GPU를 \'확보\'하는 단계에서 확보한 자원을 \'최적화\'하는 단계로 이동했다. 그런데 정확히 무엇을 최적화해야 하는가. 답은 GPU 메모리이고, 그 메모리를 모델 가중치 다음으로 크게 먹는 것이 KV 캐시다. 문제는 이 캐시가 **대화가 길어질수록 계속 커진다**는 점이다. 왜 그런지는 트랜스포머의 구조를 한 번 들여다보면 명확해진다.

### 트랜스포머는 매번 \'전체 회의\'를 연다

트랜스포머의 핵심인 Self-Attention에서 각 토큰은 세 가지 역할 벡터를 만든다. **Q(Query)**는 \"내가 궁금한 것\", **K(Key)**는 \"나를 찾는 색인\", **V(Value)**는 \"내가 가진 실제 내용\"이다. 새 토큰을 하나 만들려면 새 토큰의 Q가 **이전 모든 토큰의 K, V**와 만나야 한다. 문장이 길어질수록 회의 참석자가 계속 늘어나는 구조다.

![](./media/image1.png)

새 토큰의 Q가 이전 토큰 전원의 K·V를 참조한다

### 한 번에 한 토큰씩, 처음부터 다시?

LLM은 답변을 통째로 내놓지 않고 한 토큰씩 만든다(자기회귀 생성). 매 토큰마다 위의 \'전체 회의\'가 반복되는데, 캐시가 없다면 이미 계산했던 이전 토큰들의 K, V를 매번 처음부터 다시 계산해야 한다. 그래서 한 번 계산한 K, V를 저장해 두고 재사용한다. 이것이 KV 캐시이며, **계산 시간을 아끼는 대신 메모리로 값을 치르는 거래**다.

![](./media/image2.png)

저장된 K·V를 재사용하고 새 토큰만 계산한다

### 토큰 하나가 \'레이어 수 × 2벌\'씩 쌓인다

크기가 폭발하는 지점이 여기다. 트랜스포머는 어텐션 레이어가 수십 층 쌓인 구조라서, 토큰 1개가 들어오면 **모든 레이어마다 각각의 K와 V**를 저장해야 한다. 캐시 크기는 토큰 수에 정비례하고, 거기에 레이어 수와 헤드 수가 그대로 곱해진다.

![](./media/image3.png)

토큰 1개당 레이어마다 K·V 한 벌씩 누적된다

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>KV 캐시 크기 ≈ 토큰 수 × 레이어 수 × 헤드 수 × 헤드 차원</p>
<p>× 2 (K와 V) × 2바이트 (FP16)</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

<table>
<colgroup>
<col style="width: 33%" />
<col style="width: 33%" />
<col style="width: 33%" />
</colgroup>
<thead>
<tr>
<th><p><strong>800KB</strong></p>
<p><strong>토큰 1개당</strong></p>
<p>13B급 모델 기준 KV 캐시 크기</p></th>
<th><p><strong>1.6GB</strong></p>
<p><strong>대화 1건당</strong></p>
<p>2,000토큰 대화 하나가 점유하는 메모리</p></th>
<th><p><strong>60~80%</strong></p>
<p><strong>메모리 낭비</strong></p>
<p>기존 방식이 예약만 하고 쓰지 못하는 비율</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

숫자가 말하는 바는 분명하다. 동시 사용자가 조금만 늘어도 GPU 메모리는 순식간에 바닥나고, 새 요청은 자리가 없어 대기열에 쌓인다. GPU를 더 사는 것 말고 다른 길이 필요하다.

### 최적화가 일어나는 세 개의 층

다행히 길은 있다. 그리고 그 길은 하나가 아니라 **세 개의 층**에 걸쳐 있다. 공통점은 모두 \'쪼갠다\'는 것이다. GPU 안의 메모리를 쪼개고, GPU들 사이의 역할을 쪼개고, GPU 카드 자체를 쪼갠다. 이번 호의 나머지는 이 세 층을 위에서부터 차례로 따라간다.

![](./media/image4.png)

Efficient AI를 만드는 3층 최적화 구조

## 02 Layer 2 --- GPU 한 장을 끝까지, vLLM

vLLM은 GPU 한 장 안의 KV 캐시를 운영체제처럼 관리한다. 핵심은 PagedAttention과 Continuous Batching이다.

가장 먼저 손봐야 할 층은 GPU 내부다. 카드를 아무리 많이 확보해도 한 장 안에서 메모리를 흘리고 있다면 그 손실은 대수만큼 곱해지기 때문이다.

### 기존 방식은 KV 캐시 자리를 통째로 예약한다

기존 서빙 방식은 요청이 들어오면 그 요청이 최대로 길어질 경우를 가정해 **연속된 공간을 미리 통째로 예약**한다. 실제 답변이 짧게 끝나면 예약해 둔 공간은 그대로 버려진다. 이렇게 쓰지 못하고 낭비되는 비율이 60\~80%에 이른다.

![](./media/image5.png)

예약만 하고 쓰지 못하는 공간이 GPU 메모리를 잠식한다

### PagedAttention --- 블록 단위로 나눠 담는다

운영체제가 메모리를 \'페이지\'로 쪼개 관리하듯, vLLM은 KV 캐시를 **작은 블록 단위**로 쪼개 필요할 때마다 하나씩 할당한다. 블록이 물리적으로 연속일 필요가 없으므로 빈틈이 사라지고, 어느 요청의 블록이 어디 있는지는 별도의 블록 테이블이 기억한다. 그 결과 메모리 낭비율은 4% 미만으로 떨어진다.

![](./media/image6.png)

서로 다른 요청의 블록이 빈틈없이 섞여 배치된다

### Continuous Batching --- 자리가 비면 바로 태운다

두 번째 낭비는 시간이다. 기존 배칭은 배치에 묶인 **모든 요청이 끝날 때까지** 다음 요청이 기다려야 했다. 먼저 끝난 요청의 자리는 그동안 놀게 된다. vLLM은 한 요청이 끝나는 즉시 그 자리에 대기 중인 새 요청을 끼워 넣는다. 정해진 시각에만 출발하는 버스가 아니라, 자리가 나면 바로 태우는 지하철에 가깝다.

![](./media/image7.png)

빈틈이 사라지면서 처리량이 크게 올라간다

### 함께 맞물리는 최적화 기법

6월호에서 나열했던 vLLM 최적화 항목들은 서로 다른 자원을 겨냥한다. 앞의 두 기법이 \'공간\'과 \'시간\'을 아꼈다면, 나머지는 정밀도와 병렬성을 조정해 여력을 더 만들어낸다.

| **기법** | **무엇을 하는가** | **효과** |
|-------------------|-----------------------------|-------------------------|
| **PagedAttention** | KV 캐시를 페이지 단위로 동적 할당 | 동시 처리 시퀀스 2\~4배 |
| **Continuous Batching** | 토큰 단위 실시간 배치 | 짧은 질의와 긴 보고서 생성이 한 엔진에서 공존 |
| **Tensor Parallelism** | 단일 모델을 다중 GPU에 텐서 분할 | 20B 모델도 저지연 추론 |
| **KV Cache Quantization** | INT8/FP8 양자화로 캐시 정밀도 조정 | 캐시 메모리 50% 절감, 컨텍스트 2배 확장 |

### 파이썬 세 줄로 확인한다

이론은 복잡해도 사용법은 단순하다. 아래 코드만으로 PagedAttention과 Continuous Batching이 모두 적용된 추론이 동작한다.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p># pip install vllm</p>
<p>from vllm import LLM, SamplingParams</p>
<p>llm = LLM(model="Qwen/Qwen2.5-1.5B-Instruct")</p>
<p>params = SamplingParams(temperature=0.7, max_tokens=128)</p>
<p>outputs = llm.generate(["vLLM을 한 문장으로 설명하면?"], params)</p>
<p>print(outputs[0].outputs[0].text)</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

운영 환경에서는 **vllm serve \<모델명\>** 한 줄로 OpenAI 호환 API 서버를 띄운다. 클라이언트 코드를 바꾸지 않고도 기존 애플리케이션을 사내 추론 엔진으로 옮길 수 있다는 뜻이며, 이것이 Private AI 전환의 실무적 진입점이 된다.

## 03 Layer 3 --- GPU 여러 장을 하나처럼, llm-d

vLLM이 식당 한 곳의 주방을 최적화한다면, llm-d는 여러 지점을 거느린 본사의 역할을 한다.

GPU 한 장을 아무리 잘 써도 서비스 규모가 커지면 결국 여러 대로 늘려야 한다. 이때 단순히 로드밸런서를 앞에 두고 요청을 골고루 뿌리는 방식은 LLM 추론에서 최선이 아니다. **llm-d**는 Red Hat, Google, IBM 등이 함께 만든 쿠버네티스 네이티브 분산 추론 프레임워크로, vLLM 서버 여러 대를 하나의 팀처럼 지휘한다.

### 추론은 사실 성격이 다른 두 가지 일이다

LLM이 답변을 만드는 과정은 두 단계로 나뉜다. 입력 프롬프트 전체를 한 번에 읽어 들이는 **Prefill**은 계산이 몰리는 연산 집약적 작업이고, 토큰을 한 개씩 뽑아내는 **Decode**는 메모리 읽기가 몰리는 메모리 집약적 작업이다. 성격이 다른 두 일을 한 GPU에 함께 두면, 긴 프롬프트의 Prefill이 들어올 때마다 다른 사용자의 답변이 뚝뚝 끊긴다.

![](./media/image8.png)

긴 Prefill이 다른 사용자의 Decode를 밀어낸다

### Prefill / Decode 분리 --- 역할을 나눈다

llm-d는 Prefill 전담 GPU 풀과 Decode 전담 GPU 풀을 물리적으로 분리한다. Prefill 노드가 프롬프트를 읽어 만든 KV 캐시를 초고속 네트워크(NIXL)로 Decode 노드에 넘기면, Decode 노드는 방해받지 않고 토큰 생성에만 집중한다. 두 풀은 워크로드 특성에 따라 **각각 독립적으로 증설**할 수 있다. 입력이 긴 문서 요약이나 RAG 워크로드에서 특히 효과가 크다.

![](./media/image9.png)

역할을 나누면 답변 생성이 끊기지 않는다

### KV 캐시 인지 라우팅 --- 아는 직원에게 보낸다

두 번째 아이디어는 라우팅이다. 일반 로드밸런서는 요청을 순서대로 아무 서버에나 뿌리지만, llm-d의 스케줄러는 **어떤 워커가 어떤 대화의 KV 캐시를 들고 있는지**를 기억한다. 이어지는 대화나 같은 문서를 참조하는 RAG 요청이 오면, 이미 그 내용을 읽어 둔 워커로 보내 Prefill을 통째로 건너뛴다. 멀티턴 대화와 에이전트처럼 같은 앞부분을 반복하는 워크로드에서 첫 응답 속도가 눈에 띄게 빨라진다.

![](./media/image10.png)

캐시를 보유한 워커로 보내 Prefill을 생략한다

### 쿠버네티스 위에서 하나로 합쳐진다

이 모든 것이 쿠버네티스 표준 위에서 동작한다. 입구는 Inference Gateway, 두뇌는 캐시 인지 스케줄러, 손발은 vLLM 워커들이다. 6월호에서 소개한 4-Layer 아키텍처의 Kubernetes 계층이 이미 갖춰져 있다면, 별도의 전용 플랫폼 없이 그 위에 그대로 얹을 수 있다는 점이 실무적으로 중요하다.

![](./media/image11.png)

게이트웨이 · 스케줄러 · vLLM 워커 풀로 구성된다

### 배포와 호출

llm-d는 파이썬 라이브러리가 아니라 쿠버네티스 배포물이다. Helm 차트로 설치하고, 풀 구성을 선언한 뒤, API로 호출하는 흐름이다.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p># ① 설치 — GPU 노드가 있는 Kubernetes 클러스터에 배포한다</p>
<p>git clone https://github.com/llm-d/llm-d-infra.git</p>
<p>cd llm-d-infra/quickstart</p>
<p>./llmd-infra-installer.sh --namespace llm-d</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p># ② 설정 — Prefill/Decode 풀 구성을 선언한다 (values.yaml 개념 예시)</p>
<p>modelArtifacts:</p>
<p>uri: "hf://Qwen/Qwen2.5-7B-Instruct"</p>
<p>prefill: # 프롬프트 읽기 전담 풀</p>
<p>replicas: 2</p>
<p>decode: # 토큰 생성 전담 풀</p>
<p>replicas: 4</p>
<p>routing:</p>
<p>kvCacheAware: true # 캐시 인지 라우팅 활성화</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p># ③ 호출 — 클라이언트 코드는 vLLM 단독 구성일 때와 동일하다</p>
<p>from openai import OpenAI</p>
<p>client = OpenAI(</p>
<p>base_url="http://&lt;게이트웨이 주소&gt;/v1",</p>
<p>api_key="not-needed",</p>
<p>)</p>
<p>resp = client.chat.completions.create(</p>
<p>model="Qwen/Qwen2.5-7B-Instruct",</p>
<p>messages=[{"role": "user", "content": "llm-d를 한 문장으로 설명하면?"}],</p>
<p>)</p>
<p>print(resp.choices[0].message.content)</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

주목할 점은 세 번째 코드다. 뒤에서 서버가 1대로 돌든 100대로 돌든 **클라이언트 코드는 바뀌지 않는다**. 분산의 복잡성은 게이트웨이 뒤편에 봉인되고, 애플리케이션 팀은 표준 API만 바라보면 된다.

## 04 결론: 세 층을 하나의 운영 흐름으로

소프트웨어를 아무리 정교하게 다듬어도, GPU 카드가 통째로 점유되어 있으면 그 효율은 반쯤 무의미해진다.

여기까지가 Layer 3과 Layer 2다. 마지막으로 남은 것이 가장 아래층, 물리 GPU 자원이다. 현장에서 자주 목격되는 장면은 이렇다. PoC 과제 하나, 부서별 테스트 하나가 각각 고성능 GPU를 통째로 물고 있는데 실제 사용률은 20%도 되지 않는다. 아무리 vLLM이 카드 안의 메모리를 알뜰하게 써도, 애초에 카드가 놀고 있으면 소용이 없다.

### 남은 한 층 --- GPU 카드 자체를 쪼갠다

NVIDIA MIG(Multi-Instance GPU)는 GPU 한 장을 최대 7개의 독립 인스턴스로 분할한다. 각 인스턴스는 메모리와 연산 자원이 격리되어 서로 간섭하지 않으므로, 소규모 모델과 테스트 워크로드를 낭비 없이 배분할 수 있다.

![](./media/image12.png)

모델 크기와 목적에 맞게 필요한 만큼만 나눠 쓴다

### Xster와 NAAO --- 세 층을 잇는 운영 도구

나무에이엑스의 **Xster**와 **NAAO Red Hat AI Enterprise**는 이 MIG 기반 자원 운영과 모델 배포를 하나의 흐름으로 연결한다. Xster가 자원 할당·격리·스케줄링과 사용량 조회를 담당하고, NAMU Agentic AI 플랫폼이 모델 카탈로그와 배포를 담당하며, 두 축이 실시간으로 정보를 주고받는 구조다. 운영자는 GUI에서 여섯 단계를 따라가기만 하면 된다.

| **단계**               | **수행 내용**                                |
|------------------------|----------------------------------------------|
| **① 모델 선택**        | 카탈로그에서 서빙할 모델을 고른다            |
| **② GPU 조건 선택**    | 필요한 자원 규격과 MIG 프로파일을 지정한다   |
| **③ 자원 확인 · 할당** | 가용 자원을 확인하고 인스턴스를 배정한다     |
| **④ 모델 배포**        | 선택한 자원 위에 모델을 배포한다             |
| **⑤ Endpoint 생성**    | vLLM 기반 추론 Endpoint가 자동으로 생성된다  |
| **⑥ 상태 조회**        | GPU 사용량과 모델 상태를 실시간으로 확인한다 |

⑤단계가 이번 호의 두 이야기가 만나는 지점이다. 운영자가 버튼을 누르면 그 뒤에서 뜨는 것은 결국 **vLLM 추론 Endpoint**이고, 규모가 커지면 그 앞단을 llm-d가 받는다. 앞의 세 장에서 설명한 기술이 현장에서는 이렇게 한 번의 배포 흐름으로 압축된다.

### 한눈에 보는 3층 구조

| **계층** | **무엇을 쪼개는가** | **핵심 기술** | **효과** |
|-----------------|-------------------|--------------------|-----------------|
| **Layer 3 · GPU 간 역할** | Prefill/Decode와 요청 | llm-d | 지연 안정화 · 무중단 확장 |
| **Layer 2 · GPU 내부 메모리** | KV 캐시 | vLLM PagedAttention | 메모리 낭비 4% 미만 |
| **Layer 1 · 물리 GPU 자원** | GPU 카드 | MIG · Xster | 유휴 자원 제거 · 활용률 향상 |

결론은 단순하다. LLM 추론 효율화는 어느 한 기술을 도입하는 문제가 아니라 **세 층을 함께 맞물리게 하는 문제**다. 한 층만 최적화하면 다른 층에서 병목이 그대로 남는다. 반대로 세 층이 모두 정렬되면, 하드웨어를 늘리지 않고도 같은 자산에서 훨씬 많은 사용자를 감당할 수 있다.

그리고 이 모든 추론은 고객사 사내 서버 안에서 수행된다. 6월호에서 말한 **외부 API 호출 0건, 데이터 외부 유출 원천 차단**이라는 Private AI의 원칙이, 추론 최적화 단계에서 비용 효율과 충돌하지 않고 오히려 함께 성립하는 지점이다.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>TAKEAWAY</strong></p>
<p>GPU 카드를 쪼개고(MIG), GPU 안의 메모리를 쪼개고(vLLM), GPU들 사이의 역할을 쪼갠다(llm-d). Efficient AI는 이 세 번의 쪼개기가 하나의 운영 흐름으로 이어질 때 완성된다.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>
