---
title: 'llm-d: Fix the Router Before Adding GPUs'
description: llm-d distributed inference serving, with efficiency measured on the same four H200s
date: 2026-12-09
categories: [llm-d, vllm, kubernetes]
---

Anyone running a generative AI service hits the same problem every time users grow. When responses slow down, the first fix that comes to mind is adding more GPUs. But GPUs are expensive, and they take time to procure. So we reframed the question: is there a way to handle more requests with the GPUs we already have?

We deployed **llm-d 1.0**, a Kubernetes-based distributed inference stack, on a single GPU server and measured it side by side with a **standalone vLLM deployment**, the setup many companies use: several vLLM servers behind a plain Kubernetes Service. The core question of this test is how much the results change when only the way requests are distributed changes, with the same GPUs, the same model, and the same load.

The short version: without adding a single GPU, and by changing only the router, goodput (throughput that meets the quality targets) rose by 46%. We also found features that actually hurt in this environment. Knowing the conditions under which a feature does not help matters just as much when deciding whether to adopt it, so we include those results as well.

<table>
<colgroup>
<col style="width: 24%" />
<col style="width: 24%" />
<col style="width: 25%" />
<col style="width: 25%" />
</colgroup>
<tbody>
<tr>
<td style="text-align: center;"><p><strong>+46%</strong></p>
<p><strong>Peak goodput</strong></p>
<p>2.81 → 4.09 req/s</p></td>
<td style="text-align: center;"><p><strong>+31%</strong></p>
<p><strong>Output throughput ceiling</strong></p>
<p>3080 → 4030 tokens/s</p></td>
<td style="text-align: center;"><p><strong>0.23 s</strong></p>
<p><strong>Median TTFT at 4.5 QPS</strong></p>
<p>32.9 s for standalone vLLM</p></td>
<td style="text-align: center;"><p><strong>83%</strong></p>
<p><strong>Prefix cache hit rate</strong></p>
<p>53% for standalone vLLM</p></td>
</tr>
</tbody>
</table>

llm-d default routing vs. standalone vLLM, with the same 4 GPUs, the same model, and the same load

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<tbody>
<tr>
<td><p><strong>In-house measurement environment, AI Division</strong></p>
<p>We ran the measurements on a single server with four NVIDIA H200 NVL GPUs (141 GB each). The server has no NVLink between GPUs and no RDMA, so all GPU-to-GPU communication goes over PCIe. This condition is an important clue when interpreting the results of some features later on.</p>
<p>The software was llm-d 1.0 (EPP 1.0.0), vLLM 0.31.0, k3s v1.37.2, NVIDIA GPU Operator v26.7.2, and Gateway API Inference Extension v1.6.2. The model was Qwen3-32B-FP8, split across two replicas (TP2). Qwen3-30B-A3B was used only for the MoE comparison.</p>
<p>The workload matches the nightly measurements of the benchmark published by llm-d (Prism). Each request consists of a 6000-token system prompt (one of 150 variants) and a 1200-token question, and produces 1000 output tokens. The load rises through 12 steps from 1 to 9 requests per second, with each step lasting 5 minutes.</p>
<p>The most important metric in this article is <strong>goodput</strong>. It counts only requests whose first token arrives within 2 seconds and whose subsequent tokens each follow within 100 ms, and reports how many such requests were handled per second. High throughput means nothing to users if responses are late.</p></td>
</tr>
</tbody>
</table>

**01 Why a plain Service is not enough**

An ordinary web request is short and does not need to carry memory of earlier requests. So simply spreading requests evenly across servers, as a Kubernetes Service does, works well enough. LLM requests are different. Length and processing time vary widely from request to request, and servers keep previously read context in GPU memory as a KV cache. Sending a request to a server that has already read the same system prompt means that part need not be recomputed, but a Service knows nothing about this and distributes connections at random.

As a result, each server computes the same prompt separately, and when cache space runs short, requests already in progress get evicted and recomputed. llm-d targets exactly this point by placing in front a router that looks at both the request content and server state to pick a destination. The default routing (optimized-baseline) first picks as candidates the servers whose cache already holds the beginning of the request, then sends the request to the one with the least work in progress. **The GPUs and vLLM settings stay the same; only the way requests are routed changes.**

The figure below summarizes the three serving approaches compared in this test and a representative number for each.

![Representative numbers for three serving approaches on the same four GPUs](./media/image1.png "Representative numbers for three serving approaches on the same four GPUs")

**Figure 1** Representative numbers for three serving approaches on the same four GPUs

**02 What changed when only the router changed**

At 3 requests per second, where the load is comfortable, the goodput of the two setups is almost identical. Even so, users already feel a difference in speed: llm-d's time to first token (TTFT) was less than a third, and the interval between streamed tokens (TPOT) was about half. The real difference appeared as load increased. The table below puts the two setups side by side at each load step.

| **Target load** | **Setup** | **Output tokens/s** | **TTFT median / p99** | **TPOT median** | **Goodput (SLO attainment)** |
|----------|-------------|------------|---------------|-----------|-------------|
| **3 QPS** | Standalone vLLM | 2789 | 606 ms / 1.86 s | 48.6 ms | 2.81 (93%) |
| **3 QPS** | llm-d | 2680 | 177 ms / 0.68 s | 24.8 ms | 2.73 (94%) |
| **4 QPS** | Standalone vLLM | 3043 | 11.1 s / 56.7 s | 99.1 ms | 1.14 (29%) |
| **4 QPS** | llm-d | 3473 | 212 ms / 0.77 s | 41.4 ms | 3.58 (92%) |
| **4.5 QPS** | Standalone vLLM | 3080 | 32.9 s / 108.1 s | 101.1 ms | 0.81 (18%) |
| **4.5 QPS** | llm-d | 3854 | 233 ms / 0.78 s | 46.8 ms | 4.09 (92%) |

At 4 requests per second, the standalone vLLM setup took a median of 11 seconds to deliver the first token, and only 29% of requests met the quality targets. At 4.5 requests per second, that share fell to 18%. Under the same load, llm-d kept TTFT in the 0.2-second range and handled 92% of requests within the targets. In other words, **the point where the service starts to break down moved from 3\~4 requests per second to 5\~6**. Figure 2 shows this change across the full load range.

![Median TTFT by target load (left, log scale) and output throughput (right). Red is standalone vLLM; blue and green are llm-d default routing (default and calibrated values)](./media/image2.png "Median TTFT by target load (left, log scale) and output throughput (right). Red is standalone vLLM; blue and green are llm-d default routing (default and calibrated values)")

**Figure 2** Median TTFT by target load (left, log scale) and output throughput (right). Red is standalone vLLM; blue and green are llm-d default routing (default and calibrated values)

**The source of the gain is cache hit rate**

If requests are spread at random, every server has to hold all 150 system prompts in its cache, but GPU memory has no room for that. llm-d groups requests that use the same prompt onto the same server, raising the share of requests whose beginning is found directly in the cache from 53% to 83%. In this workload, 6000 of the 7200 request tokens are the shared prompt, so 83% is effectively the maximum attainable.

This is not specific to our server. In the same measurement that llm-d published on eight H100s, the plain Service's time to first token exceeded 4 seconds from 7 requests per second, while llm-d default routing held 0.17 seconds up to 8 requests per second. Regardless of hardware scale, any service whose requests share a common beginning can handle a larger load through routing alone. Figure 3 shows the difference in wait time users actually experience at 5 requests per second, where the baseline has already collapsed.

![Median TTFT at 5 QPS, where the baseline collapses (seconds, log scale). Standalone vLLM 67.6 s; the llm-d variants 0.3\~0.5 s](./media/image3.png "Median TTFT at 5 QPS, where the baseline collapses (seconds, log scale). Standalone vLLM 67.6 s; the llm-d variants 0.3~0.5 s")

**Figure 3** Median TTFT at 5 QPS, where the baseline collapses (seconds, log scale). Standalone vLLM 67.6 s; the llm-d variants 0.3\~0.5 s

**03 Which features actually helped**

Besides default routing, llm-d offers several other options: more sophisticated routing, a feature that extends the KV cache into CPU memory, and a feature that splits prompt processing and token generation across different GPUs. We turned these features on one at a time under the same conditions. The "vs. baseline" column in the table below is the ratio against standalone vLLM (goodput 2.81, 3080 tokens per second). Because each configuration was measured once, differences of a few percent may fall within measurement error, so please keep that in mind.

| **Setup** | **Max output tokens/s** | **Peak goodput (QPS)** | **Goodput / tokens vs. baseline** | **Median TTFT at 5 QPS** |
|----------------------|------------|-------------|-------------|-------------|
| **Standalone vLLM (baseline)** | 3080 | 2.81 (3) | Baseline | 67.6 s |
| **llm-d default routing** | 4030 | 4.09 (4.5) | +46% / +31% | 368 ms |
| **Default routing + hardware calibration** | 4081 | 4.23 (4.5) | +51% / +32% | 366 ms |
| **Precise prefix-index routing** | 4168 | 4.37 (4.5) | +56% / +35% | 445 ms |
| **Predicted-latency routing** | 3979 | 4.34 (4.5) | +54% / +29% | 340 ms |
| **Flow control (threshold 99)** | 3347 | 2.78 (3) | -1% / +9% | 45.8 s |
| **CPU KV offload (built into vLLM)** | 3557 | 3.23 (4) | +15% / +15% | 64.6 s |
| **CPU KV offload (LMCache)** | 4161 | 4.25 (5) | +51% / +35% | 318 ms |
| **Token-aware CPU tier** | 4124 | 4.27 (4.5) | +52% / +34% | 680 ms |
| **Peer-to-peer KV sharing** | 4264 | 3.98 (4.5) | +42% / +38% | 2.19 s |
| **Prefill/decode disaggregation (2P1D)** | 93 | 0 | --- | 184.5 s |

![Max output tokens/s and peak goodput by setup. The dotted line is the standalone vLLM baseline. Prefill/decode disaggregation, with goodput 0, is omitted](./media/image4.png "Max output tokens/s and peak goodput by setup. The dotted line is the standalone vLLM baseline. Prefill/decode disaggregation, with goodput 0, is omitted")

**Figure 4** Max output tokens/s and peak goodput by setup. The dotted line is the standalone vLLM baseline. Prefill/decode disaggregation, with goodput 0, is omitted

The results fall into three groups. First, **most of the improvement came from routing.** All the routing-family features, including default routing, hardware calibration, precise indexing, and predicted latency, clustered between 4.1 and 4.4 goodput, and the differences among them were too small to rank from a single measurement. Default routing alone captures most of the available gain.

Second, **features that expand the KV cache**, such as LMCache offload and the token-aware CPU tier, held roughly the same level as routing but did not push it higher. In this workload, routing alone had already brought the cache hit rate close to its ceiling, so expanding the cache further apparently had little left to give.

Finally, **features that move the KV cache off the GPU actually hurt on this server.** vLLM's built-in CPU offload stayed at 3.23 goodput, and prefill/decode disaggregation scored 0. In the disaggregated setup, the GPU that handled only token generation had a token interval of 11.4 ms, the fastest in the table, so the benefit of disaggregation itself was clear. The problem was the cost of moving the cache. Without RDMA, the cache traveled through host memory and TCP, taking about 6.5 seconds per request and pushing time to first token to several minutes. The effective bandwidth was 0.29 GB per second, only 0.5% of the theoretical PCIe figure. These features are designed on the assumption of a high-speed interconnect, so the right order is to check the hardware connectivity before adopting them.

**04 MoE models ran faster with expert-parallel placement**

We also compared placement strategies for mixture-of-experts (MoE) models, which are widely used these days. With the Qwen3-30B-A3B model on the same four GPUs, we compared tensor parallelism (TP4), which binds all four GPUs into one, against data/expert parallelism (DP4/EP4), where each GPU runs attention independently and the GPUs split only the expert layers, under the same load.

| **Setup** | **Max output tokens/s** | **Max requests handled/s** | **Peak goodput** | **TTFT / TPOT at 3 QPS** |
|------------------|--------------|--------------|-------------|---------------|
| **TP4** | 6230 | 5.91 | 6.84 | 471 ms / 172.8 ms |
| **DP4/EP4** | 8936 | 8.36 | 8.74 | 70 ms / 15.2 ms |

Expert-parallel placement delivered **43% higher output throughput, 41% more requests handled, and 28% higher goodput**, and stayed within the quality targets up to the highest measured load of 9 requests per second. Tensor parallelism requires the four GPUs to combine their results at every layer of the model, and on a server without NVLink all of this communication goes over PCIe, which is a heavy burden. With expert parallelism, communication happens only in the expert layers, so this cost is much smaller. If you serve MoE models, we recommend trying expert-parallel placement before binding the GPUs with tensor parallelism.

**05 For operational features, the settings decide success or failure**

In real services, stable operation matters as much as performance. So we also measured operational scenarios separately: split customer tiers, load that rises in steps, interactive requests mixed with batch jobs, and updates during live service. Load and metrics differ by scenario, so they cannot be compared directly with the tables above.

| **Scenario** | **Comparison** | **Result** |
|-------------------|------------------|-----------------------------------|
| **Simultaneous load from two tiers (premium and standard)** | Priority queue only / plus eviction of in-flight requests | Premium median TTFT 14.8\~19.1 s → 1.47 s. In exchange, 768 standard requests were aborted mid-generation |
| **Autoscaling under stepped load (1→4 replicas)** | Scale-up wait 300 s / 0 s | Time with 4 replicas running 539 s → 256 s, timeouts 1309 → 117. Number of requests meeting the 2 s TTFT was similar |
| **Interactive + batch jobs coexisting** | No protection / eviction / priority reservation | Interactive SLO attainment 0% → 83% → 98%. The reservation approach also had the highest batch throughput (1966 tokens per second) |
| **Rolling update of model servers during service** | Without / with graceful shutdown | Lost requests out of 1800: 3 → 0 |
| **Multi-turn agents (128 concurrent sessions)** | First-come-first-served / turn priority | Requests handled +12%. Falls short of the +150% reported in the public guide |

The notable point in these results is that the same feature can give very different results depending on its settings. For flow control, the concurrency limit suggested by the tuning tool (99) was set lower than what the GPUs can actually handle (about 150 per server), so requests sat in the queue while GPUs idled. Autoscaling moved the scale-up decision earlier by 280 seconds, but a new server needs about 210 seconds to load the model and become ready, so the number of requests meeting the targets barely increased.

Therefore **limits and thresholds should be set according to measured capacity rather than left at defaults**, and in environments where model startup takes minutes, keeping a generous minimum server count at all times works better than speeding up scaling. We also confirmed that when requests of different importance are handled together, merely reordering the queue is not enough; you need a mechanism that also adjusts requests already running.

**06 Will it work for our service?**

The gains we measured depend heavily on the nature of the workload and the hardware conditions. If you are considering adoption, we recommend checking the four items below first. In particular, how much of the beginning of your requests is shared can be estimated easily from operational logs alone, making it the first metric worth checking.

| **What to check** | **Criterion** |
|-------------------------|-----------------------------------------------|
| **How much of the request beginning is shared** | The more the beginning is shared, as with common RAG instructions, long agent tool descriptions, or accumulated context in multi-turn conversations, the greater the gain. Measure the sharing ratio from operational logs first |
| **Are there two or more replicas** | With only one replica there is nothing to route between, so routing yields no gain |
| **What are the GPU-to-GPU and node-to-node connections** | Without NVLink or RDMA, P/D disaggregation, KV offload, and peer-to-peer sharing can be a net loss. Measure the break-even with the calibration procedure first |
| **Do you use an MoE model** | Compare TP and DP/EP placement directly on the same GPUs |

Conversely, for a service where every request has entirely different input, the source of the gain, cache hits, shrinks, and so does the benefit you can expect. If there is only one server, the router has nothing to choose between, so there is no routing effect either.

**Recommended adoption order**

Based on these measurements, we suggest adopting features in stages, starting with those that have large effects and low risk. Default routing in stage 1 alone captures most of the gain we obtained in this test.

| **Stage** | **Item to adopt** | **Expected effect and what to check** |
|---------|------------------------------|----------------------------------|
| **Stage 1** | llm-d default routing, observability metrics, graceful shutdown of model servers | Large improvement in goodput and load ceiling, zero-downtime updates. Compare prefix cache hit rate and TTFT against the baseline |
| **Stage 2** | Hardware calibration values; flow control, autoscaling, and batch coexistence as the service requires | Set thresholds and limits from measured capacity. Do not leave them at defaults |
| **Stage 3** | Expert-parallel placement for MoE models | Directly compare throughput and latency against TP on the same GPUs |
| **Stage 4** | Prefill/decode disaggregation, KV offload, peer-to-peer sharing | Consider only when a high-speed interconnect such as NVLink or RDMA is available. Check the break-even between transfer and recomputation first |

**07 Caveats when interpreting the results**

Before carrying these results over directly to a customer environment, please consider a few conditions. Most settings were measured only once, so differences of a few percent in goodput may fall within the run-to-run variation. The workload was a single type with a high share of common request beginnings; we did not measure loads with little sharing or very long outputs.

The hardware was also a single server without NVLink or RDMA, so we could not reproduce the network cost of linking multiple servers, and the features that move the cache were measured under unfavorable conditions. The models were only two, Qwen3-32B-FP8 and Qwen3-30B-A3B, so absolute numbers may differ for other models or sizes. Even so, the direction, "changing the router before adding GPUs is the most cost-effective first step," is consistent with the published measurements, and we consider it a conclusion worth taking into account.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<tbody>
<tr>
<td><p><strong>Get started with NamuAX</strong></p>
<p>NamuAX supports llm-d adoption by first diagnosing the customer environment's <strong>request-sharing ratio and GPU connectivity</strong> with the same measurement framework used here, then applying features in stages, starting with those whose effects have been confirmed. Combined with Xster, our AI infrastructure operations solution, llm-d distributed inference can be run on top of MIG-based GPU allocation.</p>
<p>For adoption inquiries, please contact a NamuAX sales representative or visit www.namuax.com.</p></td>
</tr>
</tbody>
</table>

**Source** In-house measurements, AI Division (2026). Published comparison values are from the llm-d public benchmark (Prism) results.
