---
title: 자체 라이브러리 hvme 공개, 인과 엔진과 언어 모델을 묶은 빠른 분석 프레임 워크
description: 인과 엔진과 언어 모델을 묶은 인과 분석 도구 hvme를 소개하다
date: 2026-12-10
categories: [causal-inference, hvme, llm]
---

Hvme(흄)라는 이름은 18세기 스코틀랜드 철학자 데이비드 흄(David Hume, 1711--1776)에게서 따왔습니다. U 대신 V를 쓴 것은 옛 로마 비문이 U를 V로 새기던 표기(HVME)를 본뜬 것입니다. 흄의 이름을 그대로 가져오면서도 이미 같은 이름을 쓰는 여러 제품과 겹치지 않게 하려는 뜻도 있습니다.

철학자 데이비드 흄은 인과(因果)를 처음으로 철저하게 의심한 사람입니다. 『인간 본성론』(1739)과 『인간 지성에 관한 탐구』(1748)에서 그는 이렇게 물었습니다. 공 하나가 다른 공을 치면 두 번째 공이 움직입니다. 그런데 우리가 실제로 보는 것은 \"앞의 일 다음에 뒤의 일이 늘 따라온다\"는 사실뿐입니다. 앞의 일이 뒤의 일을 일으키는 힘 자체는 어디에서도 보이지 않습니다. 흄은 우리가 인과라고 부르는 것이 사실은 반복해서 함께 일어나는 것을 보고 생긴 마음의 습관이라고 보았습니다. 이것이 오늘날까지 이어지는 \'인과의 문제\'와 \'귀납의 문제\'의 출발점입니다. 흄은 같은 책에서 인과를 이렇게도 정의했습니다. \"앞의 대상이 없었다면 뒤의 대상도 결코 존재하지 않았을 것이다.\" \'그랬다면 어땠을까\'를 묻는 이 반사실적 정의는 200여 년 뒤 데이비드 루이스와 주디아 펄로 이어졌습니다. 펄이 정리한 인과의 사다리는 관찰(연관), 개입, 반사실의 세 단으로 되어 있습니다. hvme는 이 사다리의 세 단을 모두 다루며, 그 맨 위 단이 바로 흄이 던진 질문입니다.

##### 왜 지금 LLM에 hvme이 필요한가

흄의 의심은 오늘날의 대규모 언어 모델(LLM)에 놀랄 만큼 잘 들어맞습니다. LLM은 엄청난 양의 글에서 어떤 말 뒤에 어떤 말이 자주 따라오는지를 배웁니다. 흄의 말로 하면 \'늘 함께 나타나는 것\'을 익힌 습관의 기계입니다. 그래서 \"쿠폰을 받은 고객이 더 많이 샀다\"는 문장은 매끄럽게 이어 쓰지만, 쿠폰이 정말 구매를 늘렸는지는 따로 따져 보지 못합니다. 원래 구매가 많은 우수 고객에게 쿠폰이 먼저 갔을 수도 있습니다. 이렇게 상관을 인과로 착각하는 일은 사람에게도 흔하지만, 확신에 찬 문장으로 답하는 LLM에서는 더 알아차리기 어렵습니다.

실제로 인과 추론 평가에서 범용 LLM은 그럴듯한 답을 내지만 정답률은 낮습니다. 저희가 기반으로 삼은 9B 모델은 CaLM-lite에서 51.0%를 얻었습니다. 문제를 말로만 풀면 개입의 효과를 계산할 때 어떤 변수를 통제해야 하는지, 반사실 질문에서 무엇을 고정해야 하는지를 놓치기 쉽습니다. 이런 문제는 모델 크기를 키우거나 글을 더 읽힌다고 저절로 풀리지 않습니다. 흄이 말했듯, 아무리 많이 관찰해도 관찰만으로는 인과가 나오지 않기 때문입니다.

hvme는 이 한계를 정면으로 받아들이는 데서 출발합니다. 인과를 글의 습관에서 끌어내려 하지 않습니다. 대신 인과 가정을 그래프로 드러내 적고, 계산은 규칙이 분명한 인과 엔진에 맡깁니다. 언어 모델은 질문을 읽고 어떤 변수가 무엇에 영향을 주는지 정리합니다. 개입 효과와 반사실 같은 값은 엔진이 식별 조건을 확인한 뒤 계산합니다. 언어 모델은 그 결과를 사람이 읽을 수 있는 말로 옮깁니다. 계산을 맡은 덕분에 4B 모델도 기반 9B 모델보다 높은 점수를 냅니다.

hvme가 흄의 의심을 \'해결\'하는 것은 아닙니다. 어떤 그래프가 옳은지는 여전히 데이터와 현장 지식으로 판단해야 합니다. 다만 hvme는 무엇을 가정했고, 그 가정 아래에서 무엇이 계산되는지를 숨기지 않고 드러냅니다. 가정이 틀렸다면 어디가 틀렸는지 짚을 수 있고, 답이 틀렸다면 어느 단계에서 틀렸는지 되짚을 수 있습니다. 흄이 남긴 의심을 감추지 않고 검증할 수 있는 형태로 바꾸는 것, 그것이 이 이름에 담은 뜻입니다.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>hvme 한눈에 보기</strong></p>
<p><strong>구성</strong> — 인과 그래프 위에서 효과를 계산하는 인과 엔진과, 사람의 질문을 읽어 엔진에 넘기는 언어 모델로 이루어진다.</p>
<p><strong>공개</strong> — 2026년 11월 23일 PyPI에 처음 공개했고 현재 버전은 0.1.2다. 코드와 모델 모두 Apache-2.0이다.</p>
<p><strong>모델</strong> — 오픈 모델 Qwen3.5를 바탕으로 학습한 네 가지(LM 9B, LM 4B, Fast 4B, Router 4B)를 Hugging Face에서 내려받을 수 있다. 한국어 질문도 받는다.</p>
<p><strong>성능</strong> — 자체 측정에서 hvme LM 9B의 정확도는 CaLM-lite 91.8%, CauGym 75.7%다. 같은 크기의 기반 모델은 각각 51.0%, 31.3%였다. 두 평가의 평균은 41.1%에서 83.7%로 올랐다.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 01 hvme 개요 --- 계산하는 엔진, 통역하는 언어 모델

hvme는 두 부분으로 이루어져 있다. 하나는 **인과 엔진**이고 다른 하나는 **언어 모델**이다. 엔진은 인과 그래프 위에서 수학으로 효과를 계산하고, 언어 모델은 말과 계산 사이를 잇는 통역을 맡는다.

그래프는 표와 문서에서 만든다. hvme는 이를 HCG(Hvme Causal Graph)라는 형식으로 저장하며, 변수를 잇는 선마다 데이터 검정, 문서 속 문장, 언어 모델의 사전지식 가운데 무엇이 근거인지 남긴다. 만든 그래프는 데이터로 검사한 뒤에 쓴다.

### 인과 질문의 세 단계

인과에 관한 질문은 세 단계로 나뉜다. 단계마다 필요한 계산과 데이터가 다르다. 그래서 hvme는 질문이 어느 단계인지부터 가린 뒤 그에 맞는 방법으로 답한다.

| **단계** | **묻는 것** | **쿠폰으로 물으면** |
|-------------|----------------------------|-------------------------------|
| **연관** | 둘이 함께 움직이는가 | 쿠폰을 받은 고객이 더 많이 샀는가 |
| **개입** | 무언가를 바꾸면 결과가 달라지는가 | 쿠폰을 주면 매출이 오르는가 |
| **반사실** | 일어나지 않은 일은 어땠을까 | 그때 쿠폰을 주지 않았어도 그 고객은 샀을까 |

## 02 동작 원리 --- 읽고, 계산하고, 설명한다

hvme의 언어 모델은 답을 직접 지어내지 않는다. 먼저 질문을 읽어 변수와 인과 그래프, 확률로 옮겨 적고 엔진을 부른다. 엔진이 보정할 변수를 찾아 효과를 계산하면, 언어 모델은 그 결과를 근거와 함께 사람이 읽을 수 있는 답으로 풀어 쓴다.

![hvme가 질문에 답하는 세 단계: 읽기, 계산, 결론](./media/image1.png)

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>쿠폰 질문에 대한 답의 예</strong></p>
<p>“계절이 쿠폰 발행과 매출에 모두 영향을 주므로 계절을 보정해야 합니다. 보정한 쿠폰 효과는 매출 +3.2%p이며 반박 검정을 통과했습니다.”</p>
<p>※ +3.2%p는 설명을 돕기 위한 예시 수치다.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

답에는 보정한 변수와 기댄 가정, 인과 경로가 함께 나온다. 부트스트랩으로 구한 신뢰구간, 반박 검정, 그래프 검증 결과도 붙고 실험 데이터가 있으면 추정값과 맞대 본 결과까지 실린다. 결론이 틀렸을 때 어디가 틀렸는지 되짚어 볼 수 있다.

계산을 엔진에 맡긴 효과는 숫자로도 드러난다. 같은 크기의 기반 모델이 혼자 풀 때와 비교하면, 엔진을 부르는 hvme LM 9B는 CaLM-lite와 CauGym에서 40점 넘게 높은 점수를 낸다.

![기반 Qwen3.5-9B와 hvme LM 9B의 정확도 비교](./media/image2.png)

## 03 벤치마크 --- 4B 모델이 기반 9B를 앞서다

성능은 인과 추론 벤치마크 여섯 가지로 확인했다. CaLM-lite는 영어 인과 과제 45종을, CauGym은 개입 효과와 반사실 같은 인과 효과 계산 7유형을 다룬다. CLadder는 세 단계 질문을 고루 담은 인과 추론 문항이고, Corr2Cause는 변수 사이의 독립·종속 관계에서 인과를 끌어낼 수 있는지 묻는다. KoCLadder와 KoCorr2Cause는 뒤의 둘을 한국어로 기계 번역한 문항이다.

기반 모델과 견줄 수 있는 세 평가에서, 엔진을 부르는 hvme는 가벼운 4B 모델도 두 배 이상 큰 기반 9B 모델보다 점수가 높다. 계산이 많이 필요한 CauGym에서 차이가 가장 크고, 기반 모델도 어느 정도 푸는 CLadder에서는 차이가 작다. 한국어는 평가에 따라 갈린다. KoCorr2Cause에서는 영어와 점수가 같고, KoCLadder에서는 영어보다 낮다. 이 부분은 06절에서 다시 다룬다.

![벤치마크 네 가지의 모델별 정확도](./media/image3.png)

세부 수치는 아래 표와 같다. 모든 값은 AI부문이 직접 실행해 쟀으며, 기반 모델은 도구 없이, hvme는 엔진을 불러 풀었다.

| **평가** | **기반 Qwen3.5-9B** | **hvme LM 9B** |
|--------------------------------------|-----------------|-----------------|
| **CaLM-lite (영어 45개 과제 × 30문항)** | 51.0% | 91.8% |
| **CauGym (6개 세트 × 7유형 × 15문항)** | 31.3% | 75.7% |
| **위 두 평가의 평균 (목표 지표)** | 41.1% | 83.7% |
| **CLadder 150 (인과 추론 문항)** | 86.7% | 90.0% |
| **Corr2Cause 300 (정확도 / F1)** | --- | 98.0% / 0.923 |
| **KoCLadder (한국어 528문항, 3회 평균)** | --- | 78.7% |
| **KoCorr2Cause (한국어 1,157문항, 3회 평균)** | --- | 97.6% |

CLadder의 기반 모델 값은 단계별 추론 프롬프트(CausalCoT)를 쓴 결과다. 판정 전용 모델인 hvme Fast 4B는 한 번의 계산으로 CLadder 600문항에서 84.3%, CauGym 예/아니오 2,500문항에서 75.1%를 기록했다. hvme Router 4B가 질문의 단계를 맞힌 비율은 CLadder 99.7%, KoCLadder 98.7%다.

인과를 가르쳐도 일반 능력은 유지됐다. MATH-500과 KMMLU 점수는 기반 모델과 1점 안팎 차이다. 학습을 다시 하면 CLadder 150은 최대 8문항, KMMLU는 최대 2점까지 흔들리므로 그보다 작은 차이는 잡음으로 본다. 원 수치는 저장소의 bench 폴더에 있다.

## 04 활용 --- 원인 후보가 분명하고 데이터가 쌓인 곳

hvme는 원인 후보가 분명하고 데이터가 쌓여 있는 곳에서 가장 빨리 효과를 낸다.

- **제조** --- "불량률이 오른 것은 설비 때문인가, 자재 로트 때문인가", "온도를 2도 낮추면 불량이 얼마나 줄까"를 묻는다

- **IT 운영** --- 이번 장애가 메모리 누수에서 DB 락을 거쳐 일어났는지, 경로별로 효과를 나눠 본다

- **마케팅·영업** --- 캠페인과 매출의 상관이 정말 인과인지, 무엇을 보정해야 공정한 비교가 되는지 따진다

- **경영 판단** --- "그 제도를 도입하지 않았다면 결과가 달랐을까" 같은 반사실 질문을 가정과 함께 검토한다

### 쓰는 방식 세 가지

<table>
<colgroup>
<col style="width: 21%" />
<col style="width: 26%" />
<col style="width: 52%" />
</colgroup>
<thead>
<tr>
<th><strong>방식</strong></th>
<th><strong>맞는 곳</strong></th>
<th><strong>동작</strong></th>
</tr>
</thead>
<tbody>
<tr>
<td><strong>MCP 서버와 스킬(Skills)</strong></td>
<td>사내 LLM 에이전트</td>
<td>도구 17개와 스킬 아홉 개로 hvme를 붙인다. 에이전트는 그래프와 효과 추정값을 근거로 답이나 보고서를 쓴다</td>
</tr>
<tr>
<td><strong>판정 API</strong></td>
<td>많은 질문의 일괄 판정</td>
<td>예/아니오·선택·점수 질문의 답을 확률과 함께 돌려준다. 대시보드나 알림에 바로 연결한다</td>
</tr>
<tr>
<td><p><strong>파이썬 라이브러리</strong></p>
<p>pip install hvme</p></td>
<td>데이터 분석</td>
<td>표 데이터에서 인과 그래프를 만들고 검증하고 효과를 추정한다. 모델 없이도 동작한다</td>
</tr>
</tbody>
</table>

### 모델 네 가지

모델은 쓰임에 따라 네 가지로 나뉜다. 모두 Qwen3.5를 바탕으로 학습했고 한국어 질문도 받는다.

| **모델** | **Hugging Face** | **역할** |
|---------------|----------------------|------------------------------------|
| **hvme LM 9B** | namuax/hvme-lm-9b | 주 추론 모델. 질문을 읽고 엔진을 불러 답한다 |
| **hvme LM 4B** | namuax/hvme-lm-4b | 가벼운 추론 모델. 자원이 적은 환경에 맞는다 |
| **hvme Fast 4B** | namuax/hvme-fast-4b | 한 번의 계산으로 예/아니오·선택·점수를 판정한다. 확신이 0.8보다 낮으면 LM으로 넘긴다 |
| **hvme Router 4B** | namuax/hvme-router-4b | 질문이 연관·개입·반사실 중 어느 단계인지 가린다. 확신이 0.9보다 낮으면 LM이 정한다 |

## 05 사용 가이드 --- 엔진에서 에이전트까지

Hvme의 소스코드는 Github에, Python 라이브러리는 PyPI에, 모델은 Hugging Face에 공개했다.

- 코드: GitHub(<https://github.com/namuax/hvme>)

- 모델: Hugging Face( <https://huggingface.co/namuax> )

- 라이브러리: pip install hvme (<https://pypi.org/project/hvme>)

아래 순서를 따르면 GPU 없이 엔진을 먼저 써 보고, 이어서 모델과 에이전트까지 연결할 수 있다.

### STEP 1. 설치하기

PyPI에서 설치한다. 파이썬 3.10 이상이 필요하다. 기본 설치에는 그래프와 엔진, 검증, 문항 생성기(Gym)가 들어 있고 CPU만으로 돌아간다. 나머지는 쓰임에 맞춰 골라 설치한다.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>pip install hvme # 기본: 그래프, 엔진, 검증 (CPU)</p>
<p>pip install "hvme[mcp]" # MCP 서버</p>
<p>pip install "hvme[hf]" # 로컬 Hugging Face 모델</p>
<p>pip install "hvme[vllm]" # vLLM 등 OpenAI 호환 서버 연결</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

### STEP 2. GPU 없이 엔진 써 보기

예제와 스킬은 저장소에 들어 있으므로 저장소를 내려받는다. 예제는 마케팅 시나리오의 데이터를 만들고 인과 그래프를 검증한 뒤, 광고비가 매출에 주는 효과를 계산한다. 언어 모델 없이 엔진만으로 돌아가므로 노트북에서도 실행된다.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>git clone https://github.com/namuax/hvme &amp;&amp; cd hvme</p>
<p>HVME_HOME=./hvme_work python examples/01_quickstart.py</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

저장소에 실린 실행 결과는 다음과 같다. 효과의 크기와 신뢰구간, 식별 전략이 함께 나온다.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>strategy: backdoor</p>
<p>answer: 광고비를 1로 바꾸면 매출=1일 확률이 +0.211 (95% 구간 +0.185 ~ +0.241)만큼</p>
<p>달라진다. 즉 광고비는 매출을 높인다.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

파이썬에서는 단계별로 부를 수도 있다. 그래프가 데이터와 맞는지 확인하고, 효과를 식별·추정한 뒤, 질문에 답을 받는다. marketing은 앞에서 만든 그래프 이름이고 data.csv 자리에는 분석할 표의 경로를 넣는다.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>from</strong> hvme <strong>import</strong> api</p>
<p>api.validate_run("marketing", "data.csv") # 그래프 검증</p>
<p>api.engine_identify("marketing", "ad_spend", "sales", "data.csv") # 식별 전략</p>
<p>api.engine_estimate("marketing", "data.csv", "ad_spend", "sales") # 효과와 신뢰구간</p>
<p>api.engine_counterfactual("marketing", "data.csv", "ad_spend", "sales",</p>
<p>"nie", ["web_traffic"]) # 매개 효과</p>
<p>api.ask("광고비를 늘리면 매출이 오르는가?", "marketing", "data.csv")</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

### STEP 3. 모델 연결하기

글로 된 질문을 다루려면 언어 모델이 필요하다. GPU 서버에서 vLLM으로 hvme LM 9B를 띄우고, hvme가 그 서버를 쓰도록 환경 변수를 지정한다. 9B 모델은 GPU 한 장(메모리 40GB 이상 권장)으로 서빙할 수 있다.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>pip install vllm "hvme[vllm]"</p>
<p>vllm serve namuax/hvme-lm-9b --served-model-name hvme-lm --port 8011</p>
<p><strong>export</strong> HVME_LM_URL=http://127.0.0.1:8011/v1</p>
<p><strong>export</strong> HVME_LM_NAME=hvme-lm</p>
<p><strong>export</strong> HVME_LM=namuax/hvme-lm-9b # 토크나이저를 읽는 데 쓴다</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

판정 모델과 라우터는 처음 쓸 때 Hugging Face에서 자동으로 내려받는다. 다른 저장소나 로컬 폴더의 모델을 쓰려면 HVME_FAST, HVME_ROUTER에 그 이름이나 경로를 지정한다. 모델을 직접 돌리므로 GPU를 권장한다.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>pip install "hvme[hf]"</p>
<p># 내려받은 폴더를 쓰고 싶을 때만</p>
<p>hf download namuax/hvme-fast-4b --local-dir models/hvme-fast-4b</p>
<p><strong>export</strong> HVME_FAST=models/hvme-fast-4b</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

### STEP 4. 에이전트에 붙이기

Claude Code 같은 에이전트에서는 MCP 서버와 hvme 스킬 아홉 개를 등록하면 된다. 스킬은 "가정을 밝히고, 그래프를 확인하고, 도구를 부르고, 결과를 해석하고, 한계를 알린다"는 같은 순서를 따르도록 에이전트를 이끈다. 스킬은 내려받은 저장소에서 연결한다.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>mkdir -p ~/.claude/skills</p>
<p>ln -s "$PWD"/skills/hvme-* ~/.claude/skills/</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

이어서 MCP 서버를 등록한다. 서버는 도구 17개를 제공한다. 서버 이름은 스킬 본문과 맞도록 반드시 hvme로 둔다.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>pip install "hvme[mcp]"</p>
<p>claude mcp add hvme -e HVME_HOME=$PWD/hvme_work -- hvme-mcp</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

JSON으로 서버 목록을 읽는 다른 클라이언트에는 아래처럼 적는다. 문서를 읽어 그래프를 만들거나 자유로운 질문을 LLM으로 분석하려면 env에 HVME_LLM도 지정한다.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>{"mcpServers": {"hvme": {"command": "hvme-mcp",</p>
<p>"env": {"HVME_HOME": "&lt;작업 폴더 경로&gt;"}}}}</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

등록을 마치면 에이전트에게 "쿠폰이 매출을 올렸는지 data.csv로 확인해 줘"처럼 평소 말로 물으면 된다. 에이전트가 알맞은 스킬을 골라 hvme 도구를 차례로 부른다.

## 06 쓰기 전에 알아 둘 네 가지

hvme가 만능은 아니다. 쓰기 전에 네 가지를 알아 두어야 한다.

- **가정** --- 결론은 그래프와 가정이 옳을 때만 성립한다. 문서로 만든 그래프는 추출에 쓴 LLM에 기대므로, LLM의 사전지식만 근거인 선은 따로 확인해야 한다. 의료·법률·정책 판단에는 반드시 사람이 그래프와 가정을 확인해야 한다

- **엔진의 범위** --- 엔진은 이진 변수와 선형 관계로 된 구조적 인과 모형(SCM)을 다룬다. 다른 형태의 인과 관계에는 다른 추정기가 필요하다

- **문제의 형태** --- 변수와 확률로 표현되는 문제에 강하다. 기사나 보고서 속 사건에서 인과를 뽑아내는 일은 아직 약하고, 자유롭게 쓴 글을 엔진이 받을 형태로 옮기지 못할 때가 있다

- **한국어** --- KoCLadder에서 한국어 성능이 영어보다 13점쯤 낮다. 같은 문항을 한국어로 풀면 78.7%, 영어로 풀면 91.7%다

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>한국어 점수를 읽을 때</strong></p>
<p>KoCLadder는 기계 번역으로 만들어 자동 검사를 거친 평가셋이고, 사람이 모두 검수한 것은 아니다. 실행마다 최대 3점쯤 흔들려 세 번 잰 평균을 적었다.</p>
<p>모델이 한국어로만 틀린 74문항을 살펴보니 22문항은 번역 오류이거나 뜻이 모호했고, 52문항은 모델이 옳은 한국어를 잘못 읽은 경우였다.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 07 결론 --- 숫자는 엔진이, 설명은 언어 모델이

쿠폰이 매출을 올렸는지 답하려면 함께 움직인 것과 원인을 갈라야 한다. hvme는 그 계산을 인과 엔진에 맡기고, 언어 모델에는 질문을 옮기고 결과를 설명하는 일을 맡긴다. 답에는 그래프와 가정이 따라 나오므로 사람이 검토하고 고칠 수 있다.

앞으로는 한국어 문장을 읽는 힘을 키우는 학습과 평가셋 검수를 이어 갈 계획이다. 각 팀의 문제에 맞춘 시연이나 사내 에이전트 연동을 상의하려면 아래로 연락하면 된다.


### 참고 자료

hvme 저장소 v0.1.2(github.com/namuax/hvme) · PyPI(pypi.org/project/hvme)

hvme 모델(huggingface.co/namuax) --- hvme-lm-9b, hvme-lm-4b, hvme-fast-4b, hvme-router-4b

Qwen, Qwen3.5 모델 카드(huggingface.co/Qwen)

Jin et al., \"CLadder: Assessing Causal Reasoning in Language Models\" (NeurIPS 2023)

Chen et al., \"Causal Evaluation of Language Models\" (arXiv:2405.00622, 2024)
