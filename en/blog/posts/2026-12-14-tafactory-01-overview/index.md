---
title: "Trusted Agent Factory ① From Build to Runtime, Bound Together by a Single Agent Identity"
description: "A demonstration, using only open source on a single four-H200 server, of linking an AI agent's build evidence to its runtime evidence"
date: 2026-12-14
categories: [trusted-agent-factory, kubernetes, supply-chain, agentops]
---

Any organization that wants to bring AI agents into its operations ends up facing the same questions. Who built this agent, and with what? What was checked before it was deployed? What did it call while running, and what was blocked? What evaluations did it pass? Today, the answers to these questions are scattered in different places. Build records live in the CI system, signatures in the registry, call records in gateway logs, and evaluation results on someone's laptop. Each record exists, but nothing links them together to prove they describe "the same agent."

This series documents my attempt to build that link myself. I rebuilt the Trusted Software Factory (build supply chain) and AgentOps (agent operations) proposed by Red Hat using **only vanilla Kubernetes and open source**, then connected the two and demonstrated the result under the name **Trusted Agent Factory**. The core idea is simple: **all evidence from build to runtime is bound together by a single agent identity (a SPIFFE ID).**

To start with the conclusion: on a single GPU server, a new commit passed through the build, signing, scanning, and deployment gates, ran as an agent, and produced a single signed evidence package covering that agent's calls, blocks, and evaluation results. This took 11 minutes 20 seconds with no human intervention. This is, however, a proof of concept built by one person on a single node. Throughout the series, I will state both what I verified and what I did not.

<table>
<colgroup>
<col style="width: 25%" />
<col style="width: 25%" />
<col style="width: 25%" />
<col style="width: 25%" />
</colgroup>
<tbody>
<tr>
<td style="text-align: center;"><p><strong>11 min 20 sec</strong></p>
<p><strong>Commit → signed evidence package</strong></p>
<p>No human intervention, exit code 0</p></td>
<td style="text-align: center;"><p><strong>Open source only</strong></p>
<p><strong>No OpenShift</strong></p>
<p>Upstream Kubernetes + CNCF</p></td>
<td style="text-align: center;"><p><strong>43</strong></p>
<p><strong>Architecture decision records (ADRs)</strong></p>
<p>Versions, workarounds, and limitations all documented</p></td>
<td style="text-align: center;"><p><strong>1 person + AI</strong></p>
<p><strong>Development setup</strong></p>
<p>One lead and Claude Code</p></td>
</tr>
</tbody>
</table>

H200 × 4 single node · kubeadm Kubernetes · demonstrated November 2026

## 01 Why "Bind Everything to One Identity"

Standards for software supply chain security are already well established. SLSA provides provenance that proves how a build was carried out, and Sigstore provides keyless signing, with no keys to carry around, along with a public transparency log. The runtime side of AI agents is not there yet. Which models an agent called and how many times, and which tools it tried to use before being blocked, are recorded in logs whose format differs from one gateway to the next.

Connecting the two worlds requires a key that both sides use. This demonstration used two keys.

- **Image digest**: Build evidence is attached to the image digest (`sha256:...`). The deployment gate checks the signature and attestations for this digest, and confirms that the running pod has the same digest.
- **SPIFFE ID**: A running agent receives a workload identity from SPIRE, such as `spiffe://taf.local/ns/agents/sa/sample-agent`. The model gateway, tool gateway, guardrails, and traces all record the caller by this identity.

The evidence collector joins the build, deployment, runtime, and evaluation records on these two keys into a single package, and signs the package itself. This makes it possible to verify mechanically that "this agent" refers to the same subject in the build stage and the runtime stage.

![Evidence package summary — build, policy checks, deployment gate, runtime, and evaluation are bound by the same agent identity](media/summary.png)

## 02 The Overall Flow: From TSF to the Evidence Package

The flow is divided into four stages.

```
소스(GitHub → Forgejo 미러) → 빌드(Konflux·Tekton) → 스캔(Trivy·Clair·OpenGrep·ClamAV)
→ 서명(Sigstore) → 정책 검사(Conforma) → 배포 관문(Kyverno)
→ 런타임(Kagenti·MaaS 게이트웨이·MCP 게이트웨이·가드레일) → 증적 패키지
```

1. **Trusted Software Factory (build evidence)**: When a commit arrives, Konflux builds it, open-source scanners check it, and Tekton Chains signs the image and its SLSA provenance. Conforma evaluates the results against SLSA-based policy and, if there are no violations, attaches a pass attestation.
2. **Deployment gate**: Kyverno allows deployment only for images that carry a signature, provenance, and the Conforma pass attestation.
3. **Trusted AgentOps (runtime evidence)**: An agent's model calls must go through the MaaS gateway, and its tool calls through the MCP gateway. Guardrails judge inputs and outputs, and traces retain the SPIFFE ID attached by the platform. Red-teaming and benchmark evaluations also run through the same gateways.
4. **Evidence package**: The records above are bound by SPIFFE ID and image digest into JSON and HTML, uploaded to the registry as an OCI artifact, and signed keylessly.

Part 2 covers stages 1 and 2 (the build supply chain and the deployment gate), and Part 3 covers stages 3 and 4 (runtime controls and the evidence package), both in detail with real logs.

## 03 Three Common Axes: Identity, Signing, and Policy

There are more than 30 components, but only three axes run through all of them.

| Axis | Components | Role |
|---|---|---|
| Identity | SPIFFE/SPIRE, Keycloak | Issue an SVID to each workload. Automatically register the agent's Keycloak client by SPIFFE ID |
| Signing | Sigstore (self-hosted Fulcio, Rekor, TUF), Cosign | Keylessly sign images, provenance, policy results, and the evidence package, and record them in the transparency log |
| Policy | Conforma (Rego), Kyverno, Kuadrant AuthPolicy | Build verdicts, deployment admission, and authorization of model and tool calls |

I made sure identity, signing, and policy do not operate in isolation from one another. For example, the signer of the build signature is the Kubernetes service account identity of Tekton Chains, the signer of the Conforma result is the integration test service account, and the signer of the evidence package is the evidence collector's service account. Who signed which piece of evidence is always recorded as an identity.

## 04 Without OpenShift: Porting to Vanilla Kubernetes

Red Hat's original architecture assumes OpenShift. This demonstration started from the principle of using neither OpenShift nor OKD. Organizations in Korea need a setup that is not tied to a particular distribution, and with air-gapped deployment in mind, the system has to be explainable using upstream components alone.

So I replaced upstream components that depend on OpenShift-specific APIs with Kubernetes-native resources and installed them that way.

| OpenShift assumption | What replaced it |
|---|---|
| Route | Gateway API (Istio implementation) |
| SCC | Pod Security Admission |
| OLM-based installation | Helm charts and Kustomize, with rendered output committed to Git |
| ODH models-as-a-service | The same structure built directly with an Istio Gateway + Kuadrant (AuthPolicy, TokenRateLimitPolicy) |
| Commercial scanners (Snyk, etc.) | Trivy, Clair, OpenGrep, ClamAV |

The environment is a single server with four NVIDIA H200 GPUs. I built a single-node cluster (Kubernetes v1.36) with kubeadm, using Cilium as the CNI, Istio as the service mesh, and Argo CD for GitOps. GPUs were allocated to fixed roles.

| GPU | Role |
|---|---|
| 0–1 | Agent LLM `Qwen3.8-27B-FP8` (vLLM, tensor parallelism 2) |
| 2 | Guardrail classification model `Qwen3Guard-Gen-8B` |
| 3 | LLM-judge evaluation model `gemma-4-31B-it` |

Every component version is pinned to a fixed date, and charts and images are specified down to the sha256 digest. I did not use `latest` or `main` anywhere. If a system that produces evidence cannot say exactly what it is made of, its evidence is hard to trust.

## 05 How We Worked: One Person and an AI Agent

For this demonstration, one lead handled design, implementation, review, and operations together with an AI coding agent (Claude Code). To make the way we worked match the message of a trusted supply chain, I set a few rules.

- **The AI agent does not run on the server that holds the signing infrastructure.** Claude Code runs only on a laptop (Mac), and the GPU server is treated purely as a work target. This keeps an agent with shell access from residing on a node that holds signing keys.
- **Cluster changes are made only through Git.** Merging to `main` is deployment, and Argo CD reads `main` and applies it. Server-side preparation is also done only with committed scripts, and the commit hash is recorded in the execution log.
- **Humans handle sudo, keys, deletions, and policy.** The lead runs any script that needs sudo, and humans manage signing keys and administrator credentials. Policy code (Rego, Kyverno, AuthPolicy) is merged only after the lead reviews it.
- **Code written by the AI also goes through the supply chain.** The evidence collector, the sample agent, and even the evaluation and red-teaming images were built and signed by this repository's own build supply chain. This is what is known as dogfooding.
- **Every decision is recorded.** Version choices, workarounds for upstream bugs, and known limitations are documented in 43 ADRs.

Using this approach, I went through six phases (Phase 0 to 5), from building the foundation to the end-to-end demonstration. Each phase had defined completion criteria, and I moved on to the next only after all of them were verified.

| Phase | Content | Completion criteria |
|---|---|---|
| Phase 0 | Foundation: Kubernetes, GPUs, certificates, identity, secret store | 4 GPUs visible from a pod, SVID issued to a test pod |
| Phase 1 | Build supply chain (TSF) | A sample image flows automatically through build → signing → SBOM → scanning → Conforma pass |
| Phase 2 | AgentOps | Unauthorized tool and model calls and token limit overruns are blocked, traces carry the SPIFFE ID |
| Phase 3 | Deployment gate | Signed images are deployed; images that are unsigned or fail policy are rejected |
| Phase 4 | Evidence package | One agent's build, calls, and evaluation come out as a single package, and the signature verifies |
| Phase 5 | E2E demonstration | Reproduced from commit to evidence package with no human intervention |

The biggest lesson from working with an AI agent is that **setting boundaries** matters more than speed. If you do not first decide what to delegate and what humans keep control of, the faster you build, the less trustworthy the results become. I summarize the mistakes I actually made and the lessons from them at the end of Part 3.

## 06 What Was Verified and What Was Not

The result of the demonstration comes down to one line: **on the installed platform, a new commit flowed all the way to a signed evidence package with no human intervention.** There were two successful runs of this kind (26 min 38 sec and 11 min 20 sec).

There are also limitations that deserve equal weight.

- **It is a single node.** Build pods and signing components run on the same node. I used NetworkPolicy to restrict connections into the signing components and the secret store, but I do not claim SLSA L3 build isolation.
- **There is no independent reviewer.** Policy code was self-reviewed by the lead, and all other changes were written and verified by the AI agent before being merged.
- **The reproduction scope is narrow.** I did not verify reproduction from a freshly installed cluster, air-gapped installation, or behavior after a restart of the signing components.
- **The upstream projects are alpha.** Konflux, Kagenti, and MCP Gateway are all at the `v1alpha1` stage.
- **The regulatory mapping has not had legal review.** I mapped the evidence items to Korean regulatory requirements, but it has not been reviewed by legal counsel.

In the next part, I follow, through real logs, how a single commit becomes a signed image, passes the gates, and runs.

**Series contents**

1. From Build to Runtime, Bound Together by a Single Agent Identity (this post)
2. [From Commit to Signed Image: The Trusted Supply Chain and the Deployment Gate](../2026-12-15-tafactory-02-supply-chain/index.html)
3. [What Was Called and What Was Blocked: Runtime Controls and the Evidence Package](../2026-12-16-tafactory-03-runtime-evidence/index.html)
