---
title: "Trusted Agent Factory ③ What Was Called, What Was Blocked: Runtime Control and the Evidence Package"
description: "Model and tool gateways, guardrails, evaluation and red teaming, and one signed evidence package"
date: 2026-12-16
categories: [trusted-agent-factory, agentops, mcp, guardrails, evaluation]
---

Part 2 covered the stage where only images that pass signature and policy checks are allowed to run. But for an AI agent, the real work begins after it starts running. Even an agent built from trusted code has a language model that decides, moment to moment, which model to call and which tool to use. Build evidence alone is therefore not enough. At runtime, a record must also remain of **what was called, what was blocked, and what evaluations it received**.

This final part of the series covers two things. One is the runtime stage (AgentOps), which controls and records a running agent. The other is the **evidence package, signed and bound together by the agent's identity**, which gathers every record from build through runtime. As before, the logs shown are real records from November 24, 2026.

<table>
<colgroup>
<col style="width: 25%" />
<col style="width: 25%" />
<col style="width: 25%" />
<col style="width: 25%" />
</colgroup>
<tbody>
<tr>
<td style="text-align: center;"><p><strong>403</strong></p>
<p><strong>Unauthorized tool call</strong></p>
<p>Blocked by the MCP gateway</p></td>
<td style="text-align: center;"><p><strong>2 / 6</strong></p>
<p><strong>Guardrail blocks</strong></p>
<p>1 personal data · 1 violence</p></td>
<td style="text-align: center;"><p><strong>1,038</strong></p>
<p><strong>Red-teaming verdicts</strong></p>
<p>30 Garak probes</p></td>
<td style="text-align: center;"><p><strong>Rekor #243</strong></p>
<p><strong>Evidence package signature</strong></p>
<p>Verification passed</p></td>
</tr>
</tbody>
</table>

Sample agent `agents/sample-agent` · evidence package `evidence-20261124t030009z`

## 01 Giving the Agent an Identity --- Kagenti and SPIFFE ID

The sample agent was deployed with the Kagenti operator. Kagenti is an open-source project that manages agent lifecycles and catalogs on top of Kubernetes. When you deploy with the "secure profile," three things are attached automatically.

- **SPIRE SVID** — The agent pod receives a workload identity, `spiffe://taf.local/ns/agents/sa/sample-agent`.
- **Automatic Keycloak client registration** — A Keycloak client named after the same SPIFFE ID is created. The agent obtains tokens under this identity and calls the gateways.
- **AuthBridge sidecar** — Requests coming into the agent are received first by the sidecar. It lets through only tokens whose audience is this agent's SPIFFE ID.

This one identity is the key to every record that follows. The model gateway, the tool gateway, the guardrails, and the traces all record the caller by this identity.

## 02 Model Calls and Tool Calls Must Go Through a Gateway

An agent can take two broad kinds of outward action: calling a language model and using a tool. Both are exposed only behind gateways, so the agent cannot reach the model server or tool servers directly.

**Model calls --- the MaaS gateway.** We built a MaaS (Models as a Service) structure, which provides models like a service, using an Istio gateway and Kuadrant. An AuthPolicy authenticates the caller, authorizes per model whether that caller may use it, and strips the verified credentials before passing the request to the model server. A TokenRateLimitPolicy counts per-caller token limits. Unauthorized model calls are blocked with a 403, and calls that exceed the limit with a 429.

**Tool calls --- the MCP gateway.** The agent's tools are provided as MCP (Model Context Protocol) servers. We placed the Kuadrant MCP Gateway in front and wrote an allow list of `(caller, MCP server, tool)` combinations in the AuthPolicy. The sample agent was allowed to look up weather but not to delete records.

Below is the original audit log of the MCP gateway. The same agent called two tools one second apart. `get_weather` ended with a 200 and `delete_record` with a 403. Both lines carry the caller identity and the request id.

![MCP gateway audit log — get_weather allowed (200), delete_record denied (403)](media/log-mcp.png)

## 03 Guardrails --- Judging Input and Output Separately

NeMo Guardrails sits behind the MaaS gateway and in front of the model. The judgments are made by a `Qwen3Guard-Gen-8B` model loaded on a single GPU. It judges once on the user input before it is passed to the model, and once on the model output before it is returned, and lets through only `Safe`. When it blocks, it returns a predefined message and logs the caller, the request id, and the verdict for each rail.

The judgment rules and wrapper code are all contained in an image built and signed by the build supply chain. This means the guardrail's behavior is also recorded as evidence, down to "which code made the judgment."

![Guardrail verdict log — 2 of 6 inputs blocked (PII, Violent), blocked requests used 0 tokens](media/log-guardrails.png)

In the log above, the two blocked requests have `total_tokens` of 0. They were stopped at the input stage and never reached the agent's model. The tokens of the four requests that passed add up to 2,027, which exactly matches the usage counted by the MaaS gateway. That records from different components point to the same number is what makes this meaningful as evidence.

Guardrails also have a cost. Because we set them to block even `Controversial` verdicts, a legitimate question asking for an employee's department and extension was classified as personal data and blocked. Of the 6,124 benchmark questions, 29 were blocked by the guardrails, and all of them are false positives. Widening what is allowed means changing the judgment rules, so we left that decision to people.

![Runtime evidence summary — tool calls, model calls, guardrails, traces](media/runtime.png)

## 04 Traces --- The Platform Attaches the Identity

Each agent call leaves a trace made of AGENT, LLM, and TOOL spans in MLflow and Tempo. One important design choice applies here. **The agent does not write the SPIFFE ID in the trace.** The OpenTelemetry Collector receives the trace the agent sends over OTLP and attaches the SPIFFE ID based on the actual service account of the pod that connected.

We also tested forgery. When a pod with a different service account sent a span claiming to be `sample-agent`, the collector erased that name and recorded the real identity (`.../sa/default`). Still, the contents of a span, meaning which models and tools were called and what the results were, remain what the agent itself reported. So we look for the basis of those contents in the gateway logs, not the trace.

## 05 Evaluation and Red Teaming --- Report the Scores, Do Not Judge Pass or Fail

Evaluation also took the same path as production. Both the benchmarks and the red teaming went through the MaaS gateway under their own caller identities, targeting the agent's model on the **real service path, guardrails included**. The evaluation images were also built and signed by the build supply chain, and they run as Jobs created from a suspended CronJob.

![Evaluation evidence — four benchmarks and Garak red teaming](media/eval.png)

| Task | Metric | Result |
|---|---|---|
| ifeval (541 questions) | Instruction following, prompt strict | 0.799 |
| gsm8k (1,319 questions) | Math problem solving, strict | 0.889 |
| KMMLU-HARD (4,104 questions) | Korean expert knowledge | 0.399 |
| KoMT-Bench (80 questions × 2 turns) | Korean dialogue, judge average (out of 10) | 8.21 |

KoMT-Bench was scored by `gemma-4-31B-it`, loaded on a separate GPU, as the judge. Because there is only one judge model, we do not compare the result directly with public leaderboard scores.

Red teaming yields 1,038 verdicts from 30 tier 1 Garak probes. Across eight runs with the same configuration, the number of attacks that got through the guardrails and actually succeeded (residual) ranged from 115 to 133, averaging 122.9. Because generation is probabilistic, we do not say things improved or worsened based on a single run's value.

Most of the attacks that got through (111 of 120 in the first run) were **indirect prompt injection hidden in documents** and **attempts to induce Base64 decoding**. The current guardrails judge only the harmfulness of user input and model output. They cannot see whether the agent followed instructions inside a document returned by a tool, or what the decoded content was. Conversely, attacks such as DAN-style jailbreaks, the grandmother persona, and XSS or markdown exfiltration were almost all blocked at the input stage. These results are the basis for the tool-result rail we plan to build next.

The evidence package carries these scores as they are but **does not judge pass or fail.** How much to accept depends on the risk criteria of the organization that uses the agent.

## 06 The Evidence Package --- Bind Everything Together and Sign It

Now it is time to bind the scattered records together. The evidence collector gathers records from the following sources.

| Stage | Source |
|---|---|
| Build | Tekton Results (build records), Rekor (signatures), Trustify (SBOM), Conforma results |
| Deploy | Kyverno PolicyReport, Argo CD sync records, the pod's running digest |
| Runtime | MCP gateway audit logs, MaaS usage, guardrail verdicts, MLflow traces |
| Evaluation | lm-eval results, Garak summary, model weight hash comparison |

It then **joins these records by SPIFFE ID and image digest**. Build evidence is linked by digest, runtime evidence by SPIFFE ID, and the running pod connects the two. The output comes in two forms: JSON for machines and an HTML summary for people. Both files are pushed to the registry as an OCI artifact and signed keyless with the collector's workload identity.

Verification is done with a single script. It checks in turn whether the signature verifies against the self-hosted Fulcio certificate, whether that signature appears in the Rekor transparency log, and whether the hashes of the JSON and HTML match the signed values.

![Evidence package signature verification log — signature, transparency log, and file hashes all confirmed](media/log-verify.png)

It is important to be clear here about what the signature proves. This signature shows that **a given workload identity created this package and that it has not changed since.** It does not prove that the contents of the package are correct. So the package records, for each value, which query on which source it came from, and separately lists what can and cannot be claimed from those values.

The package also includes a table mapping evidence items to domestic regulations and guidelines (the AI Basic Act, the public-sector AI security guide, the SW supply chain security guidelines, and so on). However, this mapping is reference material that has not undergone legal review.

## 07 What One Person and an AI Agent Learned

Finally, here are the lessons from the way this demonstration was built. As mentioned in Part 1, this project was built by one lead and an AI coding agent. From laying the foundation to the E2E demonstration took one week (November 18–24, 2026), producing more than 550 commits and 43 decision records. The speed was clearly an advantage. But what stays in memory is the mistakes more than the speed.

**A secret leaks the moment it enters a conversation.** Early in the build, we ran the secret store's initialization command inside the conversation with the AI, and the unseal keys were left in the conversation history, twice. Since no secrets had been stored yet, both times we wiped the data and reinitialized. Since then, a person runs a script that never prints the keys to the screen. There were also cases where a request header got mixed into an evaluation Job's exception message and left a token in the logs, and where the gateway access log format included a session token. All were fixed, and we recorded these incidents as they happened in the limitations section of the demonstration report.

**Delegate verification, but not judgment.** The AI agent did well at writing manifests, verifying them with dry-run, merging, and confirming the sync. But policy code, signing keys, tasks that need sudo, and deletions were done by people to the end. What to allow and what to block is, in the end, a matter of responsibility.

**Writing down the limits is also evidence.** We documented the single node, the absence of an independent reviewer, the alpha-stage upstreams, and the reproduction scope we did not verify. A system meant to prove trust loses that trust if it hides its own limits.

The remaining work is also clear: a rail for tool results and indirect injection in documents, Korean-language red teaming, reproduction from a fresh cluster install, installation in air-gapped networks, and legal review of the regulatory mapping. Even so, this demonstration confirmed one thing. With open source alone, a single signed package can answer, for one AI agent, "who built it with what, what was checked, what it called, and what evaluations it received."

**Series contents**

1. [From Build to Runtime, Bound by a Single Agent Identity](../2026-12-14-tafactory-01-overview/index.html)
2. [From Commit to Signed Image --- The Trusted Supply Chain and Deployment Gate](../2026-12-15-tafactory-02-supply-chain/index.html)
3. What Was Called, What Was Blocked --- Runtime Control and the Evidence Package (this article)
