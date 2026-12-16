---
title: Trusted Agent Factory ② 커밋에서 서명된 이미지까지, 신뢰 공급망과 배포 관문
description: Konflux·Sigstore·Conforma·Kyverno로 만든 오픈소스 빌드 공급망, 실제 로그로 따라가기
date: 2026-12-15
categories: [trusted-agent-factory, supply-chain, sigstore, slsa, kyverno]
---

1편에서는 빌드 증적과 런타임 증적을 에이전트 신원 하나로 묶는다는 목표와 전체 구조를 소개했다. 이번 글은 그 앞쪽 절반, 개발자가 커밋을 올린 순간부터 그 코드가 서명된 이미지가 되어 클러스터에서 실행되기까지를 다룬다. Red Hat이 Trusted Software Factory(TSF)라고 부르는 구간이다.

이 구간이 답해야 할 질문은 두 가지다. **누가, 무엇으로 빌드했는가.** 그리고 **검사를 통과한 이미지만 실행되는가.** 이 글에서는 샘플 에이전트 이미지 하나가 실제로 지나간 기록을 그대로 따라가며 두 질문에 답한다. 화면에 보이는 로그는 2026년 11월 24일 증적 패키지와 클러스터 백업에서 꺼낸 실제 출력이다.

<table>
<colgroup>
<col style="width: 25%" />
<col style="width: 25%" />
<col style="width: 25%" />
<col style="width: 25%" />
</colgroup>
<tbody>
<tr>
<td style="text-align: center;"><p><strong>3분 47초</strong></p>
<p><strong>push → 서명된 이미지</strong></p>
<p>PipelineRun 시작~종료</p></td>
<td style="text-align: center;"><p><strong>31 / 0</strong></p>
<p><strong>Conforma 통과 / 위반</strong></p>
<p>SLSA 기반 정책 taf-slsa3</p></td>
<td style="text-align: center;"><p><strong>8종</strong></p>
<p><strong>오픈소스 보안 검사</strong></p>
<p>실패 0 · 경고 1</p></td>
<td style="text-align: center;"><p><strong>12 / 12</strong></p>
<p><strong>배포 관문 시나리오</strong></p>
<p>허용 4 · 거부 8 기대대로</p></td>
</tr>
</tbody>
</table>

샘플 에이전트 이미지 `agent-on-push-tdj5g` 빌드 기준

## 01 소스 --- GitHub 하나, 클러스터 안의 미러

개발자가 보는 저장소는 GitHub 하나다. 클러스터 안에는 Forgejo를 두고, GitHub 저장소를 pull 미러로 받는다. 빌드는 Forgejo 쪽에서 Pipelines-as-Code가 시작한다.

이렇게 나눈 이유는 폐쇄망이다. 개발은 GitHub에서 하더라도, 실제 기관 환경에서는 외부 저장소에 빌드를 기댈 수 없다. 빌드 트리거를 처음부터 클러스터 안의 Git 서버에 두면, 폐쇄망으로 옮길 때 GitHub 자리만 내부 Forgejo로 바꾸면 된다.

정책도 소스부터 확인한다. Conforma의 기본 규칙은 "요청한 소스와 provenance의 소스가 같은가"까지만 본다. 여기에 자체 규칙 `taf_source_repository`를 더해, provenance가 가리키는 저장소가 **애초에 빌드해도 되는 저장소인지**를 허용 목록으로 검사한다. 아무 저장소에서나 빌드한 이미지가 정상적인 provenance를 달고 들어오는 것을 막기 위해서다.

## 02 빌드와 검사 --- 상용 태스크를 오픈소스로

빌드는 Konflux가 맡는다. Konflux는 Tekton 위에서 빌드·테스트·릴리스를 묶어 주는 플랫폼이고, 커밋 하나에 대해 정해진 파이프라인을 돌린다. 샘플 에이전트의 빌드는 push 이벤트로 시작해 3분 47초 만에 끝났다.

Konflux의 기본 파이프라인에는 상용 서비스에 기대는 태스크가 있다. 이것들을 모두 오픈소스로 바꿨다.

| 검사 | 도구 | 하는 일 |
|---|---|---|
| CVE (이미지) | Clair v4.9, Trivy v0.76 | 이미지 패키지의 알려진 취약점 |
| SAST | OpenGrep v2.0 | 소스 정적 분석 (자체 규칙) |
| 악성코드 | ClamAV | 이미지 파일 악성코드 검사 |
| 기타 | Konflux 기본 태스크 | 셸·유니코드 SAST, RPM 서명, 낡은 베이스 이미지 확인 |

아래는 증적 패키지에 남은 검사 결과를 그대로 꺼낸 것이다. "수정 가능" 취약점은 0건이고, "수정 불가"는 배포판이 아직 패치를 내지 않은 베이스 이미지 취약점이다. `deprecated-base-image-check`는 경고 1건을 냈다.

![빌드 파이프라인의 보안 검사 8종 원본 결과](media/log-scans.png)

모든 검사가 실질적인 통과라고 말하지는 않는다. `rpms-signature-scan`은 통과 건수가 0이다. 이 이미지의 OS 패키지가 RPM이 아니라 deb라서 검사할 것이 없었기 때문이다. 증적 패키지에도 이렇게 숫자를 그대로 싣고, 해석은 읽는 사람이 하도록 둔다.

빌드 결과로 SPDX 형식의 SBOM(패키지 92개)이 나오고, 이것은 SBOM 저장소인 Trustify에 자동으로 올라간다.

## 03 서명 --- 키 없는 서명과 자체 호스팅 투명성 로그

이미지가 만들어지면 Tekton Chains가 두 가지에 서명한다. 하나는 이미지 자체이고, 다른 하나는 "이 이미지가 어떤 소스에서 어떤 파이프라인으로 만들어졌는가"를 담은 SLSA provenance다.

서명은 Sigstore 방식의 **keyless 서명**이다. 서명할 때마다 Fulcio가 워크로드의 쿠버네티스 서비스 계정 신원을 확인하고 짧게 쓰는 인증서를 발급한다. 오래 보관하는 서명 키가 없으니 키가 새어 나갈 걱정도 줄어든다. 대신 "언제 누가 서명했는가"는 투명성 로그인 Rekor에 남는다. 나중에 누구든 Rekor 기록으로 그 서명이 실제로 그 시각에 있었는지 확인할 수 있다.

공용 Sigstore를 쓰지 않고 Fulcio·Rekor·TUF를 클러스터 안에 직접 띄웠다. 기관 내부 빌드 기록을 공용 투명성 로그에 올릴 수 없고, 폐쇄망에서도 같은 구조가 돌아가야 하기 때문이다.

![빌드 증적 요약 — 소스, 자동 빌드, 이미지 서명, provenance, SBOM, 정책 검사](media/build.png)

샘플 에이전트 이미지에는 이렇게 세 개의 기록이 Rekor에 남았다.

| 기록 | 서명 주체 | Rekor |
|---|---|---|
| 이미지 서명 | Tekton Chains 서비스 계정 | #227 |
| SLSA provenance | Tekton Chains 서비스 계정 | #229 |
| Conforma 통과 attestation | 통합 테스트 서비스 계정 | #230 |

## 04 정책 판정 --- Conforma와 통과 증명

서명이 있다고 해서 좋은 이미지라는 뜻은 아니다. 서명은 "누가 만들었는가"를 보여 줄 뿐이다. 그래서 빌드가 끝나면 Konflux의 통합 테스트가 Conforma(옛 Enterprise Contract)로 이미지를 판정한다.

Conforma는 Rego로 쓴 정책 묶음으로 이미지의 서명, provenance, 빌드 태스크 구성, 스캔 결과를 검사한다. Red Hat이 제공하는 `slsa3` 정책에서 시작해, 앞에서 말한 소스 저장소 규칙을 더한 `taf-slsa3` 정책을 만들었다. 샘플 에이전트 이미지는 31개 항목을 통과했고, 경고와 위반은 0건이었다.

![Conforma 정책 검사 결과와 Rekor 기록 원본](media/log-conforma.png)

여기서 한 단계를 더 넣었다. Conforma가 **위반 0으로 끝났을 때만** 그 결과를 attestation(`https://taf.local/attestation/conforma/v1`)으로 이미지에 붙이고 keyless 서명한다. Conforma 결과가 파이프라인 로그에만 있으면 배포 단계에서 그것을 확인할 방법이 없다. 이미지에 서명된 통과 증명을 붙여 두면, 배포 관문이 그 증명을 직접 검사할 수 있다.

## 05 배포 관문 --- 통과 증명이 없는 이미지는 실행되지 않는다

관문은 Kyverno가 맡는다. Kyverno v1.20의 `ImageValidatingPolicy`로 정책 `taf-images`를 만들고, TSF 이미지를 쓰는 네임스페이스에서 다음 세 가지가 모두 있는 이미지만 허용했다.

1. 자체 호스팅 Fulcio가 발급한 인증서로 한 Tekton Chains 서명
2. SLSA provenance attestation
3. Conforma 통과 attestation

에이전트가 실행되는 `agents` 네임스페이스에는 정책을 하나 더 두었다. `agents-images`는 TSF 이미지와 정해진 사이드카 이미지 말고는 아무것도 허용하지 않는다. 두 정책 모두 동작은 Deny다. 조건을 못 채우면 파드가 아예 만들어지지 않는다.

관문이 실제로 동작하는지는 데모 스크립트로 확인했다. 쿠버네티스 API 서버에 dry-run으로 파드 생성을 요청해, 허용되어야 할 것과 거부되어야 할 것을 하나씩 시험한다.

| 기대 | 시나리오 |
|---|---|
| 허용 | 서명·provenance·Conforma 통과가 모두 있는 TSF 이미지 |
| 허용 | `agents`에 TSF 이미지 |
| 허용 | 증적 수집기 이미지 |
| 허용 | 관문 범위 밖 네임스페이스 |
| 거부 | Conforma attestation이 없는 이미지 |
| 거부 | Chains 서명이 없는 artifact |
| 거부 | digest가 아니라 태그로 참조한 이미지 |
| 거부 | `agents`에 외부 이미지(nginx) |
| 거부 | `kubectl debug`로 외부 이미지를 붙이기 |
| 거부 | `kubectl debug`로 서명 없는 artifact 붙이기 |
| 거부 | 증적 네임스페이스에 Conforma 없는 이미지 |
| 거부 | 증적 네임스페이스에 태그 참조 이미지 |

`kubectl debug`를 따로 넣은 데는 이유가 있다. 파드 생성만 막으면, 이미 떠 있는 파드에 임시 컨테이너(ephemeral container)를 붙이는 방식으로 관문을 우회할 수 있다. 그래서 정책 대상에 `pods/ephemeralcontainers`를 함께 넣었다. 열두 개 시나리오는 모두 기대대로 판정됐다.

관문 통과는 사후에도 확인한다. Kyverno는 실행 중인 파드를 주기적으로 다시 검사해 PolicyReport를 남긴다. 아래는 샘플 에이전트 파드의 PolicyReport 원본이다. 두 정책 모두 `pass`다.

![Kyverno PolicyReport — 실행 중인 에이전트 파드의 관문 판정](media/log-kyverno.png)

마지막으로 증적 수집기는 **빌드한 이미지와 실제로 실행 중인 이미지가 같은지**를 digest로 대조한다. 빌드 증적이 아무리 좋아도, 실행 중인 것이 다른 이미지라면 의미가 없기 때문이다.

![빌드한 이미지와 실행 중인 이미지의 digest가 같고, 관문 정책 두 개가 pass다](media/gate.png)

## 06 정직하게 적어 둔 한계

이 구간에서 확인하지 못했거나 일부러 주장하지 않은 것들이다.

- **SLSA L3 격리를 주장하지 않는다.** 단일 노드라 빌드 파드와 서명 구성요소가 같은 노드에서 돈다. 서명 구성요소와 비밀 저장소(OpenBao)로 들어오는 연결은 NetworkPolicy로 호출자별로 제한했고, 32개 항목이 기대대로 막히는 것을 확인했다. 그래도 노드 수준의 격리는 아니다.
- **서명 주체만으로는 부족한 부분이 있다.** Conforma 결과에 서명하는 통합 테스트 서비스 계정을 같은 네임스페이스의 다른 파이프라인도 쓸 수 있다. 서명 주체만으로 "Conforma 태스크가 만들었다"까지 증명하지는 못한다.
- **통과 증명은 그 시점의 정책 기준이다.** 정책이 바뀌어도 이미 붙은 attestation을 다시 검사하지 않는다.
- **배포 후 취약점 관리는 없다.** 빌드 시점의 스캔 결과만 있고, 배포 뒤에 새로 알려진 취약점을 추적하는 기록은 없다.
- **SBOM 필드를 다 채우지 않는다.** NTIA 최소 항목을 모두 채우지 않고, 이미지 공급자 이름이 실제 제작자가 아닌 업스트림 이름으로 적힌다.

빌드 공급망은 결국 "믿을 수 있는 이미지만 실행된다"까지를 보장한다. 하지만 AI 에이전트는 실행된 다음부터가 진짜 위험이다. 믿을 수 있는 이미지라도 운영 중에 무엇을 부를지는 모르기 때문이다. 다음 편에서는 실행 중인 에이전트의 모델·툴 호출을 어떻게 통제하고 기록했는지, 그리고 모든 증적을 어떻게 서명된 패키지 하나로 묶었는지를 다룬다.

**시리즈 목차**

1. [빌드부터 런타임까지, 에이전트 신원 하나로 묶다](../2026-12-14-tafactory-01-overview/index.md)
2. 커밋에서 서명된 이미지까지 --- 신뢰 공급망과 배포 관문 (이 글)
3. [무엇을 호출했고 무엇이 막혔나 --- 런타임 통제와 증적 패키지](../2026-12-16-tafactory-03-runtime-evidence/index.md)
