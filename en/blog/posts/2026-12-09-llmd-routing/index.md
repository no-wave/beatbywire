---
title: 'llm-d: Fix the Router Before Adding GPUs'
description: llm-d distributed inference serving, with efficiency measured on the same four H200 GPUs
date: 2026-12-09
categories: [llm-d, vllm, kubernetes]
---

Anyone running a generative AI service hits the same problem as users grow. When responses slow down, the first fix that comes to mind is adding more GPUs. But GPUs are expensive, and they take time to procure. So we rephrased the question: is there a way to handle more requests with the GPUs we already have?

We deployed **llm-d 1.0**, a Kubernetes-based distributed inference stack, on a single GPU server and measured it against a **standalone vLLM deployment**, the setup many companies use: several vLLM servers behind a plain Kubernetes Service. The core question of this test is how much the results change when only the way requests are distributed changes, with the same GPUs, the same model, and the same load.

In short, we added no GPUs and only swapped the router, and the throughput that met quality targets (goodput) rose 46%. We also found features that made things worse in this environment. Knowing where a feature does not help matters just as much when deciding whether to adopt it, so we include those results too.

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
<td><p><strong>In-house measurement environment, AI Division</strong></p>
<p>We ran the measurements on a single server with four NVIDIA H200 NVL GPUs (141 GB each). The server has no NVLink between GPUs and no RDMA, so all GPU-to-GPU communication goes over PCIe. This condition is an important clue for interpreting the results of some features later on.</p>
<p>The software was llm-d 1.0 (EPP 1.0.0), vLLM 0.31.0, k3s v1.37.2, NVIDIA GPU Operator v26.7.2, and Gateway API Inference Extension v1.6.2. The model was Qwen3-32B-FP8, split across two replicas (TP2). Qwen3-30B-A3B was used only for the MoE comparison.</p>
<p>The workload matches the nightly measurements of llm-d's public benchmark (Prism). Each request consists of one of 150 distinct 6000-token system prompts plus a 1200-token question, and produces 1000 output tokens. The load rises through 12 steps from 1 to 9 requests per second, with each step held for 5 minutes.</p>
<p>The most important metric in this article is <strong>goodput</strong>. It counts only requests whose first token arrives within 2 seconds and whose subsequent tokens each arrive within 100 ms, and reports how many such requests are served per second. High throughput means nothing to users if responses are late.</p></td>
</tr>
</tbody>
</table>

**01 Why a Plain Service Is Not Enough**

A typical web request is short and does not need to remember earlier requests. Simply spreading requests evenly across servers, as a Kubernetes Service does, works well enough. LLM requests are different. Length and processing time vary widely from request to request, and each server keeps previously read context in GPU memory as a KV cache. Sending a request to a server that has already read the same system prompt means that part need not be recomputed, but a Service knows nothing about this and distributes connections at random.

As a result, each server computes the same prompt separately, and when cache space runs short, requests already in progress get evicted and recomputed. llm-d targets exactly this problem by placing in front a router that looks at both the request content and server state when choosing a destination. The default routing (optimized-baseline) first picks the servers whose cache already holds the beginning of the request, then sends the request to the one with the least work in progress among them. **The GPUs and vLLM settings stay the same; only the way requests are routed changes.**

The figure below summarizes the three serving approaches compared in this test, with a representative number for each.

![Representative numbers for three serving approaches on the same four GPUs](./media/image1.png "Representative numbers for three serving approaches on the same four GPUs")

**Figure 1** Representative numbers for three serving approaches on the same four GPUs

**02 What Changed When Only the Router Changed**

At 3 requests per second, where load is comfortable, the goodput of the two setups is nearly identical. Users still notice a difference in speed, though: the llm-d side's time to first token (TTFT) was less than a third, and the interval between streamed tokens (TPOT) was about half. The real difference appeared as load rose. The table below puts the two setups side by side at each load step.

| **Target load** | **Setup** | **Output tokens/s** | **TTFT median / p99** | **TPOT median** | **Goodput (SLO attainment)** |
|----------|-------------|------------|---------------|-----------|-------------|
| **3 QPS** | Standalone vLLM | 2789 | 606 ms / 1.86 s | 48.6 ms | 2.81 (93%) |
| **3 QPS** | llm-d | 2680 | 177 ms / 0.68 s | 24.8 ms | 2.73 (94%) |
| **4 QPS** | Standalone vLLM | 3043 | 11.1 s / 56.7 s | 99.1 ms | 1.14 (29%) |
| **4 QPS** | llm-d | 3473 | 212 ms / 0.77 s | 41.4 ms | 3.58 (92%) |
| **4.5 QPS** | Standalone vLLM | 3080 | 32.9 s / 108.1 s | 101.1 ms | 0.81 (18%) |
| **4.5 QPS** | llm-d | 3854 | 233 ms / 0.78 s | 46.8 ms | 4.09 (92%) |

At 4 requests per second, the standalone vLLM setup took a median of 11 seconds to deliver the first token, and only 29% of requests met the quality targets. At 4.5 requests per second, that share fell to 18%. Under the same load, llm-d kept TTFT in the 0.2-second range and served 92% of requests within the targets. In other words, **the point where the service starts to break down moved from 3\~4 requests per second to 5\~6**. Figure 2 shows this change across the whole load range.

![Median TTFT by target load (left, log scale) and output throughput (right). Red: standalone vLLM; blue and green: llm-d default routing (default and calibrated values)](./media/image2.png "Median TTFT by target load (left, log scale) and output throughput (right). Red: standalone vLLM; blue and green: llm-d default routing (default and calibrated values)")

**Figure 2** Median TTFT by target load (left, log scale) and output throughput (right). Red: standalone vLLM; blue and green: llm-d default routing (default and calibrated values)

**The source of the gain is the cache hit rate**

When requests are distributed at random, every server has to hold all 150 system prompts in its cache, and GPU memory does not have that much room. llm-d groups requests that use the same prompt onto the same server, raising the rate at which the beginning of a request is found directly in the cache from 53% to 83%. In this workload, 6000 of a request's 7200 tokens are the shared prompt, so 83% is effectively the maximum reachable.

This is not specific to our server. In the same measurement that llm-d published on eight H100 GPUs, a plain Service pushed TTFT past 4 seconds from 7 requests per second, while llm-d default routing held it at 0.17 seconds up to 8 requests per second. Regardless of hardware scale, for a service whose requests share a common beginning, routing alone raises the load it can handle. Figure 3 shows the difference in the wait users actually experience at 5 requests per second, where the baseline has already collapsed.

![Median TTFT (seconds, log scale) at 5 QPS, where the baseline collapsed. Standalone vLLM 67.6 s; llm-d variants 0.3~0.5 s](./media/image3.png "Median TTFT (seconds, log scale) at 5 QPS, where the baseline collapsed. Standalone vLLM 67.6 s; llm-d variants 0.3~0.5 s")

**Figure 3** Median TTFT (seconds, log scale) at 5 QPS, where the baseline collapsed. Standalone vLLM 67.6 s; llm-d variants 0.3\~0.5 s

**03 Which Features Actually Helped**

Besides default routing, llm-d offers several other options: more sophisticated routing, features that extend the KV cache into CPU memory, and features that split prompt processing and token generation onto different GPUs. We switched these features on one at a time under the same conditions. The "vs. baseline" column in the table below is the ratio against standalone vLLM (goodput 2.81, 3080 tokens per second). Each setting was measured once, so differences of a few percent may fall within measurement error.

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

![Max output tokens/s and peak goodput by setup. The dashed line is the standalone vLLM baseline. Prefill/decode disaggregation, with goodput 0, is omitted](./media/image4.png "Max output tokens/s and peak goodput by setup. The dashed line is the standalone vLLM baseline. Prefill/decode disaggregation, with goodput 0, is omitted")

**Figure 4** Max output tokens/s and peak goodput by setup. The dashed line is the standalone vLLM baseline. Prefill/decode disaggregation, with goodput 0, is omitted

The results fall into three groups. First, **most of the gain came from routing.** The routing-based features (default routing, hardware calibration, precise indexing, and predicted latency) all clustered between 4.1 and 4.4 goodput, and the differences among them were too small to rank from a single measurement. Default routing alone captures most of the available gain.

Second, **features that extend the KV cache**, such as LMCache offload and the token-aware CPU tier, **stayed at a level similar to routing** but did not lift it any higher. In this workload, routing alone had already pushed the cache hit rate close to its ceiling, so extending the cache further had little left to gain.

Third, **features that move the KV cache off the GPU actually hurt on this server.** vLLM's built-in CPU offload stayed at 3.23 goodput, and prefill/decode disaggregation scored 0. In the disaggregated setup, the GPU that handled only token generation had a token interval of 11.4 ms, the fastest in the table, so the advantage of disaggregation itself was clear. The problem was the cost of moving the cache. With no RDMA, the cache traveled through host memory and TCP, taking about 6.5 seconds per request and pushing time to first token to several minutes. The effective bandwidth was 0.29 GB per second, only 0.5% of the theoretical PCIe figure. These features are designed around high-speed interconnects, so check the hardware connectivity before adopting them.

**04 MoE Models Were Faster with Expert Parallelism**

We also compared deployment layouts for Mixture-of-Experts (MoE) models, which are increasingly common. We loaded Qwen3-30B-A3B onto the same four GPUs and compared tensor parallelism (TP4), which binds the four GPUs into one, against data/expert parallelism (DP4/EP4), where each GPU runs attention independently and the GPUs split only the expert layers, under the same load.

| **Setup** | **Max output tokens/s** | **Max requests served/s** | **Peak goodput** | **TTFT / TPOT at 3 QPS** |
|------------------|--------------|--------------|-------------|---------------|
| **TP4** | 6230 | 5.91 | 6.84 | 471 ms / 172.8 ms |
| **DP4/EP4** | 8936 | 8.36 | 8.74 | 70 ms / 15.2 ms |

The expert-parallel layout delivered **43% higher output throughput, 41% more requests served, and 28% higher goodput**, and stayed within the quality targets up to 9 requests per second, the highest load we measured. Tensor parallelism requires the four GPUs to combine their results at every layer of the model, and on a server without NVLink all of that communication goes over PCIe, which is a heavy burden. With expert parallelism, communication happens only at the expert layers, so this cost is much smaller. If you serve MoE models, we recommend trying expert-parallel placement before settling on tensor parallelism.

**05 For Operational Features, Settings Decide Success**

In a real service, stable operation matters as much as performance. So we also measured operational scenarios separately: split customer tiers, load that rises in steps, interactive requests mixed with batch jobs, and updates during service. Load and metrics differ by scenario, so these results cannot be compared directly with the earlier tables.

| **Scenario** | **Comparison** | **Result** |
|-------------------|------------------|-----------------------------------|
| **Simultaneous load from two customer tiers (premium and standard)** | Priority queue only / plus eviction of in-flight requests | Premium median TTFT 14.8\~19.1 s → 1.47 s. In exchange, 768 standard requests were aborted mid-generation |
| **Autoscaling under stepped load (1→4 replicas)** | Scale-up wait of 300 s / 0 s | Time with 4 replicas running 539 s → 256 s, timeouts 1309 → 117. Number of requests meeting the 2 s TTFT was similar |
| **Interactive + batch coexistence** | No protection / eviction / priority reservation | Interactive SLO attainment 0% → 83% → 98%. The reservation approach also had the highest batch throughput (1966 tokens per second) |
| **Rolling update of model servers during service** | No graceful shutdown / with graceful shutdown | Dropped requests out of 1800: 3 → 0 |
| **Multi-turn agents (128 concurrent sessions)** | First-come-first-served / turn priority | Requests served +12%. Short of the +150% reported in the public guide |

The notable point in these results is that the same feature can produce very different outcomes depending on its settings. For flow control, the concurrency limit proposed by the tuning tool (99) was set lower than what the GPUs can actually handle (about 150 per server), so requests sat in the queue while GPUs idled. Autoscaling moved the scale-up decision 280 seconds earlier, but a new server needs about 210 seconds to load the model and become ready, so the number of requests meeting the targets barely increased.

Therefore, **limits and thresholds should be set from measured capacity rather than left at defaults**, and in environments where model startup takes minutes, keeping a comfortable minimum server count at all times is more effective than speeding up scaling. We also confirmed that when requests of different importance are handled together, reordering the queue alone is not enough, and a mechanism that also adjusts requests already running is needed.

**06 Will It Work for Our Service?**

The gains we measured depend heavily on the nature of the workload and the hardware. If you are considering adoption, we recommend checking the four items below first. In particular, how much of each request's beginning is shared can be estimated easily from production logs alone, so it is the first metric worth checking.

| **What to check** | **Criteria** |
|-------------------------|-----------------------------------------------|
| **How much of the request beginning is shared** | The more the beginning is shared, as with common RAG instructions, long agent tool descriptions, or accumulated multi-turn context, the bigger the gain. Measure the sharing ratio from production logs first |
| **Are there two or more replicas** | With only one replica there is nothing to route between, so routing brings no gain |
| **What connects GPUs and nodes** | Without NVLink or RDMA, P/D disaggregation, KV offload, and peer-to-peer sharing may be a net loss. Measure the break-even point with the calibration procedure first |
| **Do you use an MoE model** | Compare TP and DP/EP layouts directly on the same GPUs |

Conversely, for a service where every request has completely different input, the source of the gain (cache hits) shrinks, and so does the expected benefit. With only one server, the router has nothing to choose from, so there is no routing benefit either.

**Recommended Adoption Order**

Based on this measurement, we suggest adopting in stages, starting with what has the largest effect and lowest risk. Stage 1 alone, default routing, captures most of the gain we measured.

| **Stage** | **What to adopt** | **Expected effect and what to verify** |
|---------|------------------------------|----------------------------------|
| **Stage 1** | llm-d default routing, observability metric collection, graceful shutdown for model servers | Large gains in goodput and load ceiling, zero-downtime updates. Compare prefix cache hit rate and TTFT against the baseline |
| **Stage 2** | Hardware calibration values; flow control, autoscaling, and batch coexistence as the service requires | Set thresholds and limits from measured capacity. Do not use defaults as they are |
| **Stage 3** | Expert-parallel placement for MoE models | Compare throughput and latency against TP directly on the same GPUs |
| **Stage 4** | Prefill/decode disaggregation, KV offload, peer-to-peer sharing | Consider only with high-speed links such as NVLink or RDMA. Check the break-even between transfer and recomputation first |

**07 Caveats When Interpreting the Results**

Before carrying these results over to a customer environment, please keep a few conditions in mind. Most settings were measured only once, so goodput differences of a few percent may fall within run-to-run variation. The workload was a single type with a high share of common request beginnings; we did not measure loads with little sharing or very long outputs.

The hardware was also a single server without NVLink or RDMA, so we could not reproduce the network cost of linking multiple servers, and the features that move the cache were measured under unfavorable conditions. The models were only two, Qwen3-32B-FP8 and Qwen3-30B-A3B, so absolute numbers may differ with other models or sizes. Even so, the direction, "the most cost-effective first step is to change the router before adding GPUs," agrees with the public measurement results, and we consider it a conclusion worth taking into account.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<tbody>
<tr>
<td><p><strong>Get Started with NamuAX</strong></p>
<p>NamuAX supports llm-d adoption using the same measurement framework as this test. We first diagnose your environment's <strong>request sharing ratio and GPU connectivity</strong>, then apply features in stages, starting with those whose effect has been confirmed. Combined with Xster, our AI infrastructure operations solution, you can run llm-d distributed inference on top of MIG-based GPU allocation.</p>
<p>For adoption inquiries, contact a NamuAX sales representative or visit <a href="https://www.namuax.com">www.namuax.com</a>.</p></td>
</tr>
</tbody>
</table>

**Source** In-house measurements, AI Division (2026). Public comparison values are from llm-d's public benchmark (Prism) results.
