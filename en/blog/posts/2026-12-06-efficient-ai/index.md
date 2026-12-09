---
title: 'LLM Serving Strategies for Efficient AI: From vLLM to llm-d'
description: Starting from the KV cache bottleneck, a three-layer structure that raises inference efficiency from a single GPU to an entire cluster
date: 2026-12-06
categories: [llm-serving, vllm, llm-d]
---

Last June's issue covered **"A Full Stack Agentic AI Strategy for Enterprise Private AI."** One section in that article passed by quickly: vLLM inference optimization. PagedAttention, Continuous Batching, and llm-d distributed inference each got a single line, but we never explained what problems those technologies solve or how.

This issue expands that one section into a full deep dive. If the June issue described the strategy of "why Private AI," this issue asks "what engine makes the economics of that strategy actually work?" The TCO savings that Private AI promises ultimately depend on how frugally the inference engine uses its GPUs.

The story starts from a single bottleneck: the **KV cache**. We then look in turn at how the optimizations that resolve this bottleneck happen across three distinct layers, and close by introducing Xster Enterprise (hereafter Xster) and the NAAO: Red Hat AI Enterprise solution, which tie those three layers into one operational flow.

## 01 The Bottleneck --- The Real Culprit Eating Your GPUs

GPUs run short not only because models are large. There is also a KV cache that quietly swells as tokens accumulate.

As the June issue pointed out, the core challenge in AI infrastructure has moved from "securing" GPUs to "optimizing" the resources already secured. But what exactly should be optimized? The answer is GPU memory, and after model weights, the KV cache consumes the most of it. The problem is that this cache **keeps growing as the conversation gets longer**. Why that happens becomes clear once you look inside the transformer architecture.

### The Transformer Holds a "Full Meeting" Every Time

In Self-Attention, the core of the transformer, each token produces three role vectors. **Q (Query)** is "what I am curious about," **K (Key)** is "the index that finds me," and **V (Value)** is "the actual content I hold." To generate a new token, the new token's Q must meet **the K and V of all previous tokens**. The longer the sentence, the more attendees the meeting has.

![](./media/image1.png)

The new token's Q references the K and V of every previous token

### One Token at a Time, Starting Over Each Time?

An LLM does not produce its answer all at once but one token at a time (autoregressive generation). The "full meeting" above repeats for every token, and without a cache, the K and V of previous tokens that were already computed would have to be recomputed from scratch each time. So the K and V values are stored once computed and reused. This is the KV cache, a **trade that saves computation time by paying with memory**.

![](./media/image2.png)

Stored K and V are reused, and only the new token is computed

### Each Token Piles Up "Number of Layers × 2" Entries

This is where the size explodes. A transformer stacks dozens of attention layers, so when one token comes in, **separate K and V must be stored for every layer**. The cache size is directly proportional to the number of tokens, and the number of layers and heads multiply on top of that.

![](./media/image3.png)

For each token, one set of K and V accumulates per layer

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>KV cache size ≈ tokens × layers × heads × head dimension</p>
<p>× 2 (K and V) × 2 bytes (FP16)</p></th>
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
<p><strong>Per token</strong></p>
<p>KV cache size for a 13B-class model</p></th>
<th><p><strong>1.6GB</strong></p>
<p><strong>Per conversation</strong></p>
<p>Memory occupied by a single 2,000-token conversation</p></th>
<th><p><strong>60~80%</strong></p>
<p><strong>Memory waste</strong></p>
<p>Share that conventional approaches reserve but never use</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

What the numbers say is clear. With even a modest increase in concurrent users, GPU memory runs out almost instantly, and new requests pile up in the queue with no room to run. We need a way forward other than simply buying more GPUs.

### The Three Layers Where Optimization Happens

Fortunately, there is a way, and it is not one path but spans **three layers**. What they share is that all of them "split things up." We split the memory inside a GPU, split the roles among GPUs, and split the GPU card itself. The rest of this issue follows these three layers from the top down.

![](./media/image4.png)

The three-layer optimization structure behind Efficient AI

## 02 Layer 2 --- Squeezing Every Drop from One GPU, vLLM

vLLM manages the KV cache inside a single GPU the way an operating system manages memory. The key pieces are PagedAttention and Continuous Batching.

The first layer to fix is inside the GPU. No matter how many cards you secure, if memory leaks within each one, that loss is multiplied by the number of cards.

### The Conventional Approach Reserves KV Cache Space in One Piece

When a request arrives, conventional serving **reserves a contiguous block of space up front**, assuming the request could grow to its maximum length. If the actual answer ends up short, the reserved space is simply thrown away. The share wasted this way reaches 60~80%.

![](./media/image5.png)

Space that is reserved but never used eats into GPU memory

### PagedAttention --- Divide Into Blocks and Pack Them In

Just as an operating system manages memory by splitting it into "pages," vLLM splits the KV cache into **small blocks** and allocates them one at a time as needed. Since blocks do not need to be physically contiguous, the gaps disappear, and a separate block table remembers where each request's blocks are. As a result, the memory waste rate drops below 4%.

![](./media/image6.png)

Blocks from different requests are interleaved with no gaps

### Continuous Batching --- Board Someone the Moment a Seat Opens

The second waste is time. With conventional batching, the next requests had to wait **until every request in the batch finished**. The seats of requests that finished early sat idle in the meantime. vLLM slips a waiting new request into the slot the moment a request finishes. It is less like a bus that departs only at fixed times and more like a subway that lets people on as soon as a seat opens.

![](./media/image7.png)

As gaps disappear, throughput rises substantially

### Optimization Techniques That Work Together

The vLLM optimization items listed in the June issue each target a different resource. While the first two techniques saved "space" and "time," the rest create additional headroom by tuning precision and parallelism.

| **Technique** | **What it does** | **Effect** |
|-------------------|-----------------------------|-------------------------|
| **PagedAttention** | Dynamically allocates the KV cache in page units | 2~4x concurrent sequences |
| **Continuous Batching** | Real-time batching at the token level | Short queries and long report generation coexist in one engine |
| **Tensor Parallelism** | Splits a single model's tensors across multiple GPUs | Low-latency inference even for 20B models |
| **KV Cache Quantization** | Adjusts cache precision via INT8/FP8 quantization | 50% less cache memory, 2x context extension |

### Verifying It in Three Lines of Python

The theory is complicated, but usage is simple. The code below alone runs inference with both PagedAttention and Continuous Batching applied.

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

In production, a single line, **vllm serve \<model name\>**, brings up an OpenAI-compatible API server. This means existing applications can be moved onto an in-house inference engine without changing client code, and that is the practical entry point for a Private AI transition.

## 03 Layer 3 --- Many GPUs as One, llm-d

If vLLM optimizes the kitchen of a single restaurant, llm-d plays the role of headquarters overseeing multiple branches.

No matter how well you use a single GPU, once the service grows you eventually have to scale out to several. Simply placing a load balancer in front and spreading requests evenly is not the best approach for LLM inference. **llm-d** is a Kubernetes-native distributed inference framework built jointly by Red Hat, Google, IBM, and others, and it directs multiple vLLM servers like a single team.

### Inference Is Actually Two Different Kinds of Work

The process by which an LLM produces an answer splits into two stages. **Prefill**, which reads in the entire input prompt at once, is compute-intensive work where computation is concentrated. **Decode**, which extracts tokens one at a time, is memory-intensive work where memory reads are concentrated. If you put these two different kinds of work on the same GPU, every time a long prompt's Prefill arrives, other users' answers stutter.

![](./media/image8.png)

A long Prefill pushes aside other users' Decode

### Prefill / Decode Separation --- Dividing the Roles

llm-d physically separates a GPU pool dedicated to Prefill from a GPU pool dedicated to Decode. The Prefill node reads the prompt and passes the resulting KV cache over an ultra-fast network (NIXL) to the Decode node, which then focuses solely on token generation without interruption. The two pools can be **scaled independently** according to workload characteristics. The effect is especially large for long-input document summarization and RAG workloads.

![](./media/image9.png)

With roles divided, answer generation no longer stutters

### KV Cache-Aware Routing --- Send It to the Employee Who Knows

The second idea is routing. An ordinary load balancer sprays requests across any server in turn, but llm-d's scheduler remembers **which worker holds the KV cache for which conversation**. When a follow-up message or a RAG request referencing the same document arrives, it is sent to the worker that has already read that content, skipping Prefill entirely. For workloads that repeat the same opening portion, such as multi-turn conversations and agents, time to first response becomes noticeably faster.

![](./media/image10.png)

Requests are sent to the worker holding the cache, skipping Prefill

### Everything Comes Together on Kubernetes

All of this runs on standard Kubernetes. The entrance is the Inference Gateway, the brain is the cache-aware scheduler, and the hands and feet are the vLLM workers. If the Kubernetes layer of the 4-Layer architecture introduced in the June issue is already in place, it is practically important that llm-d can be layered on top as is, without a separate dedicated platform.

![](./media/image11.png)

Composed of a gateway, a scheduler, and a pool of vLLM workers

### Deployment and Invocation

llm-d is not a Python library but a Kubernetes deployment artifact. The flow is to install it with a Helm chart, declare the pool configuration, and call it through the API.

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

The third block of code is the one to notice. Whether one server or a hundred are running behind it, **the client code does not change**. The complexity of distribution is sealed behind the gateway, and the application team only needs to look at the standard API.

## 04 Conclusion: Three Layers as One Operational Flow

However finely you polish the software, if a GPU card is occupied wholesale, that efficiency is half meaningless.

So far we have covered Layer 3 and Layer 2. What remains is the bottom layer, the physical GPU resources. A scene often witnessed in the field goes like this: a single PoC project and a single departmental test each hold a high-performance GPU outright, while actual utilization is under 20%. However frugally vLLM uses the memory inside the card, it makes no difference if the card is sitting idle to begin with.

### The Remaining Layer --- Splitting the GPU Card Itself

NVIDIA MIG (Multi-Instance GPU) partitions a single GPU into up to seven independent instances. Each instance has isolated memory and compute resources and does not interfere with the others, so small models and test workloads can be allocated without waste.

![](./media/image12.png)

Split only as much as needed to fit the model size and purpose

### Xster and NAAO --- Operational Tools That Connect the Three Layers

NAMU AX's **Xster** and **NAAO Red Hat AI Enterprise** connect this MIG-based resource operation and model deployment into a single flow. Xster handles resource allocation, isolation, scheduling, and usage lookup, the NAMU Agentic AI platform handles the model catalog and deployment, and the two axes exchange information in real time. Operators only need to follow six steps in the GUI.

| **Step**               | **What it does**                                |
|------------------------|----------------------------------------------|
| **① Select a model**        | Choose the model to serve from the catalog            |
| **② Select GPU conditions**    | Specify the required resource spec and MIG profile   |
| **③ Check and allocate resources** | Check available resources and assign instances     |
| **④ Deploy the model**        | Deploy the model onto the selected resources             |
| **⑤ Create an endpoint**    | A vLLM-based inference endpoint is created automatically  |
| **⑥ Check status**        | View GPU usage and model status in real time |

Step ⑤ is where this issue's two stories meet. When the operator clicks the button, what comes up behind it is ultimately a **vLLM inference endpoint**, and as scale grows, llm-d takes over the front end. The technologies explained in the previous three chapters are compressed into a single deployment flow like this in the field.

### The Three-Layer Structure at a Glance

| **Layer** | **What is split** | **Core technology** | **Effect** |
|-----------------|-------------------|--------------------|-----------------|
| **Layer 3 · Roles across GPUs** | Prefill/Decode and requests | llm-d | Stable latency · zero-downtime scaling |
| **Layer 2 · Memory inside a GPU** | KV cache | vLLM PagedAttention | Memory waste under 4% |
| **Layer 1 · Physical GPU resources** | GPU cards | MIG · Xster | Idle resources eliminated · higher utilization |

The conclusion is simple. Making LLM inference efficient is not a matter of adopting any single technology but of **getting the three layers to mesh together**. Optimize only one layer, and the bottleneck remains in another. Conversely, when all three layers are aligned, the same assets can serve far more users without adding hardware.

And all of this inference runs inside the customer's own servers. This is where the Private AI principle stated in the June issue, **zero external API calls and fundamental prevention of data leakage**, does not conflict with cost efficiency at the inference optimization stage but instead holds together with it.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>TAKEAWAY</strong></p>
<p>Split the GPU card (MIG), split the memory inside the GPU (vLLM), and split the roles among GPUs (llm-d). Efficient AI is complete when these three splits connect into a single operational flow.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>
