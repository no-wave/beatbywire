---
title: 'llm-d: Fix the Router Before Adding GPUs'
description: llm-d distributed inference serving, with efficiency measured directly on the same four H200 GPUs
date: 2026-12-09
categories: [llm-d, vllm, kubernetes]
---

Anyone running a generative AI service hits the same problem every time usage grows. When responses start to slow down, the first fix that comes to mind is buying more GPUs. But GPUs are expensive, and they take time to procure. So we asked a slightly different question: is there a way to handle more requests with the GPUs we already have?

We deployed **llm-d 1.0**, a Kubernetes-based distributed inference stack, on a single GPU server and measured it side by side with a **standalone vLLM deployment**, the setup many companies use: several vLLM servers behind an ordinary Kubernetes Service. The point of this measurement is how much the results change when only the way requests are distributed changes, with the same GPUs, the same model, and the same load.

The short version: without adding a single GPU, just by swapping the router, throughput that meets the quality targets (goodput) rose by 46%. We also found a feature that actually made things worse in this environment. Knowing under which conditions a feature doesn't help matters just as much when deciding whether to adopt it, so we have included those results as well.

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

llm-d default routing vs. standalone vLLM, on the same 4 GPUs, the same model, and the same load

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<tbody>
<tr>
<td><p><strong>AI Division in-house measurement environment</strong></p>
<p>Measurements were run on a single server with four NVIDIA H200 NVL GPUs (141 GB each). The server has no NVLink between GPUs and no RDMA, so all GPU-to-GPU communication goes over PCIe. This matters later when interpreting the results of some features.</p>
<p>The software was llm-d 1.0 (EPP 1.0.0), vLLM 0.31.0, k3s v1.37.2, NVIDIA GPU Operator v26.7.2, and Gateway API Inference Extension v1.6.2. The model was Qwen3-32B-FP8, deployed as two replicas (TP2). Qwen3-30B-A3B was used only for the MoE comparison.</p>
<p>The workload matches the nightly measurement of the benchmark published by llm-d (Prism). Each request consists of one of 150 distinct 6000-token system prompts plus a 1200-token question, and produces 1000 output tokens. The load was raised in 12 steps from 1 to 9 requests per second, holding each step for 5 minutes.</p>
<p>The most important metric in this article is <strong>goodput</strong>. It counts only requests whose first token arrived within 2 seconds and whose subsequent tokens followed within 100 ms each, and reports how many such requests were served per second. High throughput means nothing to users if responses arrive late.</p></td>
</tr>
</tbody>
</table>

**01 Why a plain Service isn't enough**

Ordinary web requests are short and don't need to carry memory of earlier requests. Spreading them evenly across several servers, as a Kubernetes Service does, works well enough. LLM requests are different. Length and processing time vary widely from request to request, and each server keeps the context it has already read in GPU memory as a KV cache. If a request goes to a server that has already read the same system prompt, that part doesn't need to be recomputed. A Service knows nothing of this and distributes connections at random.

As a result, each server computes the same prompt separately, and when cache space runs short, in-flight requests get evicted and recomputed. llm-d targets exactly this point by placing in front a router that looks at both the request content and the server state when choosing where to send a request. The default routing (optimized-baseline) first picks as candidates the servers whose cache already holds the beginning of the request, then sends the request to the one with the least work in progress. **The GPU and vLLM settings are untouched; only the way requests are routed changes.**

The figure below shows the three serving approaches compared in this measurement, with representative numbers for each.

![Representative numbers for three serving approaches on the same four GPUs](./media/image1.png "Representative numbers for three serving approaches on the same four GPUs")

**Figure 1** Representative numbers for three serving approaches on the same four GPUs

**02 What changed with only the router swapped**

At 3 requests per second, where the load is comfortable, the two configurations have almost the same goodput. Even so, users already feel a difference: llm-d's time to first token (TTFT) was less than a third, and the interval between streamed tokens (TPOT) was about half. The real difference appeared as load increased. The table below lines up the two configurations at each load step.

| **Target load** | **Configuration** | **Output tokens/s** | **TTFT median / p99** | **TPOT median** | **Goodput (SLO attainment)** |
|----------|-------------|------------|---------------|-----------|-------------|
| **3 QPS** | Standalone vLLM | 2789 | 606 ms / 1.86 s | 48.6 ms | 2.81 (93%) |
| **3 QPS** | llm-d | 2680 | 177 ms / 0.68 s | 24.8 ms | 2.73 (94%) |
| **4 QPS** | Standalone vLLM | 3043 | 11.1 s / 56.7 s | 99.1 ms | 1.14 (29%) |
| **4 QPS** | llm-d | 3473 | 212 ms / 0.77 s | 41.4 ms | 3.58 (92%) |
| **4.5 QPS** | Standalone vLLM | 3080 | 32.9 s / 108.1 s | 101.1 ms | 0.81 (18%) |
| **4.5 QPS** | llm-d | 3854 | 233 ms / 0.78 s | 46.8 ms | 4.09 (92%) |

At 4 requests per second, the standalone vLLM configuration took 11 seconds on average to deliver the first token, and only 29% of requests met the quality targets. At 4.5 requests per second that share fell to 18%. Under the same load, llm-d kept TTFT in the 0.2-second range and served 92% of requests within the targets. In other words, **the point where the service starts to break down moved from 3\~4 requests per second to 5\~6.** Figure 2 shows this shift across the full range of load.

![Median TTFT by target load (left, log axis) and output throughput (right). Red: standalone vLLM; blue and green: llm-d default routing (default and calibrated values)](./media/image2.png "Median TTFT by target load (left, log axis) and output throughput (right). Red: standalone vLLM; blue and green: llm-d default routing (default and calibrated values)")

**Figure 2** Median TTFT by target load (left, log axis) and output throughput (right). Red: standalone vLLM; blue and green: llm-d default routing (default and calibrated values)

**The source of the improvement is the cache hit rate**

When requests are spread randomly, every server would have to hold all 150 system prompts in its cache, and GPU memory doesn't have that much room. llm-d groups requests that use the same prompt onto the same server, raising the rate at which the beginning of a request is found directly in the cache from 53% to 83%. In this workload, 6000 of a request's 7200 tokens are the shared prompt, so 83% is effectively the maximum attainable.

This is not specific to our server. In the same measurement that llm-d published on eight H100 GPUs, a plain Service pushed time to first token past 4 seconds from 7 requests per second, while llm-d default routing held it at 0.17 seconds up to 8 requests per second. Regardless of hardware scale, for any service whose requests share a common beginning, routing alone raises the load the system can handle. Figure 3 shows the difference in the wait users actually experience at 5 requests per second, where the baseline has already collapsed.

![Median TTFT at 5 QPS, where the baseline has collapsed (seconds, log axis). Standalone vLLM 67.6 s; llm-d variants 0.3\~0.5 s](./media/image3.png "Median TTFT at 5 QPS, where the baseline has collapsed (seconds, log axis). Standalone vLLM 67.6 s; llm-d variants 0.3~0.5 s")

**Figure 3** Median TTFT at 5 QPS, where the baseline has collapsed (seconds, log axis). Standalone vLLM 67.6 s; llm-d variants 0.3\~0.5 s

**03 Which features actually helped**

Besides default routing, llm-d offers other options: more sophisticated routing, a feature that extends the KV cache into CPU memory, and a feature that splits prompt processing and token generation onto different GPUs. We turned these features on one at a time under the same conditions. The versus-baseline column in the table below gives ratios against standalone vLLM (goodput 2.81, 3080 tokens per second). Each setting was measured once, so please keep in mind that differences of a few percent may fall within measurement error.

| **Configuration** | **Max output tokens/s** | **Peak goodput (QPS)** | **Goodput / tokens vs. baseline** | **Median TTFT at 5 QPS** |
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

![Max output tokens/s and peak goodput by configuration. The dotted line is the standalone vLLM baseline. Prefill/decode disaggregation, with goodput 0, is omitted](./media/image4.png "Max output tokens/s and peak goodput by configuration. The dotted line is the standalone vLLM baseline. Prefill/decode disaggregation, with goodput 0, is omitted")

**Figure 4** Max output tokens/s and peak goodput by configuration. The dotted line is the standalone vLLM baseline. Prefill/decode disaggregation, with goodput 0, is omitted

The results fall into three groups. First, **most of the improvement came from routing.** The routing-family features (default routing, hardware calibration, precise indexing, predicted latency) all clustered between 4.1 and 4.4 goodput, and the differences among them were too small to rank from single measurements. Default routing alone captures most of the available gain.

Second, **features that widen the KV cache**, such as LMCache offload and the token-aware CPU tier, stayed at a level similar to routing but did not push beyond it. In this workload, routing alone had already brought the cache hit rate close to its ceiling, so widening the cache seems to have had little left to gain.

Third, **features that move the KV cache out of the GPU actually hurt on this server.** vLLM's built-in CPU offload stayed at 3.23 goodput, and prefill/decode disaggregation scored 0. In the disaggregated setup, the GPU handling only token generation had a token interval of 11.4 ms, the fastest in the table, so the advantage of disaggregation itself was clear. The problem was the cost of moving the cache. Without RDMA, the cache traveled through host memory and TCP, taking about 6.5 seconds per request and several minutes to reach the first token. The effective bandwidth was 0.29 GB per second, only 0.5% of the theoretical PCIe figure. These features are designed on the assumption of a high-speed interconnect, so the first step before adopting them is to check the hardware connectivity.

**04 MoE models were faster with expert-parallel placement**

We also compared deployment layouts for mixture-of-experts (MoE) models, which are increasingly common. With the Qwen3-30B-A3B model on the same four GPUs, we compared tensor parallelism (TP4), which ties the four GPUs together as one, against data/expert parallelism (DP4/EP4), where each GPU runs attention independently and the expert layers are split among them, under the same load.

| **Configuration** | **Max output tokens/s** | **Max requests served/s** | **Peak goodput** | **TTFT / TPOT at 3 QPS** |
|------------------|--------------|--------------|-------------|---------------|
| **TP4** | 6230 | 5.91 | 6.84 | 471 ms / 172.8 ms |
| **DP4/EP4** | 8936 | 8.36 | 8.74 | 70 ms / 15.2 ms |

Expert-parallel placement delivered **43% higher output throughput, 41% more requests served, and 28% higher goodput**, and stayed within the quality targets up to 9 requests per second, the highest load we measured. With tensor parallelism, the four GPUs must combine their results at every layer of the model, and on a server without NVLink all of that communication goes over PCIe, which becomes a heavy burden. With expert parallelism, communication happens only at the expert layers, so this cost is much smaller. If you serve MoE models, we recommend trying expert-parallel placement before tying GPUs together with tensor parallelism.

**05 For operational features, the settings make or break the result**

In real services, stable operation matters as much as performance. We therefore also measured operational scenarios separately: a mix of customer tiers, load that rises in steps, interactive requests mixed with batch jobs, and updates during live service. Load and metrics differ across scenarios, so they cannot be compared directly with the earlier tables.

| **Scenario** | **Comparison** | **Result** |
|-------------------|------------------|-----------------------------------|
| **Simultaneous load from two customer tiers (premium and standard)** | Priority queue only / plus eviction of in-flight requests | Premium median TTFT 14.8\~19.1 s → 1.47 s. In exchange, 768 standard requests were aborted mid-generation |
| **Autoscaling under stepped load (1→4 replicas)** | Scale-up wait of 300 s / 0 s | Time to 4 replicas running 539 s → 256 s, timeouts 1309 → 117. Number of requests meeting the 2 s TTFT was similar |
| **Interactive + batch coexistence** | No protection / eviction / priority reservation | Interactive SLO attainment 0% → 83% → 98%. The reservation approach also had the highest batch throughput (1966 tokens per second) |
| **Rolling update of model servers during service** | Without / with graceful shutdown | Lost requests out of 1800: 3 → 0 |
| **Multi-turn agents (128 concurrent sessions)** | First-come-first-served / turn priority | Requests served +12%. Short of the +150% reported in the public guide |

The notable point in these results is that the same feature can produce very different outcomes depending on its settings. For flow control, the concurrency limit (99) suggested by the tuning tool was set lower than what the GPUs can actually handle (about 150 per server), so requests sat in the queue while the GPUs were left idle. Autoscaling brought the scale-up decision forward by as much as 280 seconds, but a new server took about 210 seconds to load the model and become ready, so the number of requests meeting the targets barely increased.

So **limits and thresholds should be set from measured capacity rather than left at defaults**, and in environments where starting a model takes minutes, keeping a comfortable minimum number of servers running at all times works better than speeding up scale-out. We also confirmed that when requests of different importance are handled together, merely reordering the queue is not enough; you need a mechanism that also adjusts requests that are already running.

**06 Will it work for our service?**

The gains we observed depend heavily on the nature of the workload and the hardware. If you are considering adoption, we recommend checking the four items below first. How much the beginnings of requests are shared in particular can easily be estimated from production logs alone, making it the best metric to check first.

| **What to check** | **Criteria** |
|-------------------------|-----------------------------------------------|
| **How much do requests share their beginning?** | The more the beginning is shared, as with common RAG instructions, long tool descriptions for agents, or the accumulated context of multi-turn conversations, the larger the gain. Measure the sharing ratio from production logs first |
| **Are there two or more replicas?** | With a single replica there is nothing to route between, so routing brings no gain |
| **What connects GPUs and nodes?** | Without NVLink or RDMA, P/D disaggregation, KV offload, and peer-to-peer sharing may be a net loss. Measure the break-even point with the calibration procedure first |
| **Do you use MoE models?** | Compare TP and DP/EP placement directly on the same GPUs |

Conversely, for a service where every request has completely different input, cache hits, the source of the gain, become rarer, so the expected benefit shrinks. With only one server, there is nothing for the router to choose between, so there is no routing effect either.

**Recommended adoption order**

Based on these measurements, we suggest adopting features in stages, starting with those that have the largest effect and the lowest risk. Stage 1's default routing alone captures most of the gain we saw in this measurement.

| **Stage** | **What to adopt** | **Expected effect and what to check** |
|---------|------------------------------|----------------------------------|
| **Stage 1** | llm-d default routing, observability metrics, graceful shutdown for model servers | Large gains in goodput and maximum sustainable load, plus zero-downtime updates. Compare prefix cache hit rate and TTFT against the baseline |
| **Stage 2** | Hardware calibration values; flow control, autoscaling, and batch coexistence as the service requires | Set thresholds and limits from measured capacity. Do not leave defaults as they are |
| **Stage 3** | Expert-parallel placement for MoE models | Directly compare throughput and latency against TP on the same GPUs |
| **Stage 4** | Prefill/decode disaggregation, KV offload, peer-to-peer sharing | Consider only when a high-speed interconnect such as NVLink or RDMA is available. Check the break-even point between transfer and recomputation first |

**07 Caveats when interpreting the results**

Before carrying these results over to a customer environment, please keep a few conditions in mind. Most settings were measured only once, so differences of a few percent in goodput can fall within run-to-run variation. The workload was a single type with a high share of common prefixes; loads with little sharing or very long outputs were not measured.

The hardware was also a single server without NVLink or RDMA, so we could not reproduce the network cost of linking multiple servers, and the features that move the cache were measured under unfavorable conditions. The models were just two, Qwen3-32B-FP8 and Qwen3-30B-A3B, so absolute numbers may differ for other models or sizes. Even so, the direction, "before adding GPUs, change the router first, the most cost-effective first step," is consistent with published measurements, and we consider it a conclusion worth drawing on.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<tbody>
<tr>
<td><p><strong>Get started with NamuAX</strong></p>
<p>Using the same measurement framework as this study, NamuAX first diagnoses the <strong>request-sharing ratio and GPU connectivity</strong> of a customer's environment, then supports llm-d adoption by applying the features proven effective in stages. Combined with Xster, our AI infrastructure operations solution, llm-d distributed inference can be run together on top of MIG-based GPU allocation.</p>
<p>For adoption inquiries, please contact a NamuAX sales representative or visit www.namuax.com.</p></td>
</tr>
</tbody>
</table>

**Source** AI Division in-house measurements (2026). Public comparison figures are from the llm-d public benchmark (Prism) results.
