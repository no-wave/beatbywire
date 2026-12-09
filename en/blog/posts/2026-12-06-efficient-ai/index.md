---
title: 'LLM Serving Strategies for Efficient AI: From vLLM to llm-d'
description: Starting from the KV cache bottleneck, a three-layer structure that raises inference efficiency from a single GPU to an entire cluster
date: 2026-12-06
categories: [llm-serving, vllm, llm-d]
---

Last June's issue covered **"A Full Stack Agentic AI Strategy for Enterprise Private AI."** One section in that piece went by quickly: vLLM inference optimization. PagedAttention, Continuous Batching, and llm-d distributed inference each got a single line, but we never explained what problems those technologies solve or how.

This issue unfolds that one section into a full deep dive. If the June issue asked "why Private AI?", this issue asks "what engine makes the economics of that strategy actually work?" The TCO savings that Private AI promises ultimately depend on how efficiently the inference engine uses the GPU.

The story starts from a single bottleneck: the **KV cache**. We then walk through how the optimizations that address this bottleneck happen at three distinct layers, and close by introducing Xster Enterprise (hereafter Xster) and the NAAO: Red Hat AI Enterprise solution, which tie those three layers into one operational flow.

## 01 The Bottleneck --- The Real Culprit Eating Your GPU

Models being large is not the only reason GPUs run short. There is also the KV cache, which quietly swells as tokens accumulate.

As the June issue noted, the central challenge in AI infrastructure has shifted from 'securing' GPUs to 'optimizing' the resources you have secured. But what exactly should be optimized? The answer is GPU memory, and after model weights, the KV cache is the largest consumer of that memory. The problem is that this cache **keeps growing as the conversation gets longer**. Looking at the structure of the transformer makes the reason clear.

### The Transformer Calls a 'Full Meeting' Every Time

In Self-Attention, the core of the transformer, each token produces three role vectors. **Q (Query)** is "what I want to know," **K (Key)** is "the index for finding me," and **V (Value)** is "the actual content I hold." To generate a new token, the new token's Q must meet the **K and V of every previous token**. It is a structure in which the meeting gets more attendees as the sentence grows longer.

![](./media/image1.png)

The new token's Q references the K and V of all previous tokens

### One Token at a Time, From Scratch Each Time?

An LLM does not produce an answer all at once; it generates one token at a time (autoregressive generation). The 'full meeting' above repeats for every token, and without a cache, the K and V of earlier tokens that have already been computed would have to be recomputed from scratch each time. So the K and V computed once are stored and reused. This is the KV cache, a **trade in which you pay with memory to save computation time**.

![](./media/image2.png)

Stored K and V are reused, and only the new token is computed

### Each Token Accumulates 'Layers × 2' Entries

This is where the size explodes. A transformer stacks dozens of attention layers, so when one token comes in, **its own K and V must be stored for every layer**. Cache size is directly proportional to the number of tokens, and the number of layers and heads multiplies on top of that.

![](./media/image3.png)

For each token, one set of K and V accumulates per layer

```text
KV 캐시 크기 ≈ 토큰 수 × 레이어 수 × 헤드 수 × 헤드 차원
               × 2 (K와 V) × 2바이트 (FP16)
```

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

The numbers speak clearly. With even a small increase in concurrent users, GPU memory runs out almost immediately, and new requests pile up in the queue with no room to run. We need a path other than simply buying more GPUs.

### The Three Layers Where Optimization Happens

Fortunately, there is a way. And it is not a single path but spans **three layers**. What they have in common is that all of them 'split things up.' They split the memory inside a GPU, split the roles among GPUs, and split the GPU card itself. The rest of this issue follows these three layers from the top down.

![](./media/image4.png)

The three-layer optimization structure that makes Efficient AI

## 02 Layer 2 --- Squeezing Everything Out of a Single GPU with vLLM

vLLM manages the KV cache inside a single GPU the way an operating system manages memory. The key is PagedAttention and Continuous Batching.

The first layer to fix is the inside of the GPU. No matter how many cards you secure, if each one leaks memory, that loss is multiplied by the number of cards.

### The Conventional Approach Reserves KV Cache Space in One Piece

When a request arrives, the conventional serving approach assumes the request could grow to its maximum length and **reserves a contiguous block of space up front**. If the actual answer ends up short, the reserved space is simply wasted. The share wasted this way, unused, reaches 60~80%.

![](./media/image5.png)

Space that is reserved but never used eats into GPU memory

### PagedAttention --- Splitting Into Blocks

Just as an operating system manages memory by splitting it into 'pages,' vLLM splits the KV cache into **small blocks** and allocates them one at a time as needed. Because blocks do not need to be physically contiguous, the gaps disappear, and a separate block table remembers where each request's blocks are. As a result, the memory waste rate falls below 4%.

![](./media/image6.png)

Blocks from different requests are interleaved with no gaps

### Continuous Batching --- Boarding Immediately When a Seat Opens

The second waste is time. With conventional batching, the next request had to wait **until every request in the batch finished**. The seats of requests that finished earlier sat idle in the meantime. vLLM slips a waiting request into that seat the moment one request finishes. It is less like a bus that departs only at fixed times and more like a subway that lets you board as soon as there is room.

![](./media/image7.png)

As the gaps disappear, throughput rises significantly

### Optimization Techniques That Work Together

The vLLM optimization items listed in the June issue each target a different resource. While the first two techniques saved 'space' and 'time,' the rest create additional headroom by adjusting precision and parallelism.

| **Technique** | **What it does** | **Effect** |
|-------------------|-----------------------------|-------------------------|
| **PagedAttention** | Dynamically allocates the KV cache in page units | 2~4x more concurrent sequences |
| **Continuous Batching** | Real-time batching at the token level | Short queries and long report generation coexist on one engine |
| **Tensor Parallelism** | Splits a single model across multiple GPUs as tensors | Low-latency inference even for 20B models |
| **KV Cache Quantization** | Adjusts cache precision with INT8/FP8 quantization | 50% less cache memory, 2x context extension |

### Verifying It in Three Lines of Python

The theory is complex, but usage is simple. The code below alone runs inference with both PagedAttention and Continuous Batching applied.

```python
# pip install vllm
from vllm import LLM, SamplingParams

llm = LLM(model="Qwen/Qwen2.5-1.5B-Instruct")
params = SamplingParams(temperature=0.7, max_tokens=128)

outputs = llm.generate(["vLLM을 한 문장으로 설명하면?"], params)
print(outputs[0].outputs[0].text)
```

In production, a single line, **vllm serve \<model name\>**, brings up an OpenAI-compatible API server. This means you can move existing applications to an in-house inference engine without changing client code, and that becomes the practical entry point for a Private AI transition.

## 03 Layer 3 --- Making Many GPUs Behave Like One with llm-d

If vLLM optimizes the kitchen of a single restaurant, llm-d plays the role of headquarters overseeing many branches.

No matter how well you use one GPU, as service scale grows you eventually have to scale out to several. Simply putting a load balancer in front and spreading requests evenly is not the best approach for LLM inference. **llm-d** is a Kubernetes-native distributed inference framework built jointly by Red Hat, Google, IBM, and others, and it conducts multiple vLLM servers like a single team.

### Inference Is Actually Two Different Kinds of Work

The process by which an LLM produces an answer splits into two stages. **Prefill**, which reads the entire input prompt at once, is a compute-intensive task where computation is concentrated. **Decode**, which emits tokens one at a time, is a memory-intensive task where memory reads are concentrated. If you put these two differently natured jobs on the same GPU, every time a long prompt's Prefill arrives, other users' answers stutter.

![](./media/image8.png)

A long Prefill pushes out other users' Decode

### Prefill/Decode Disaggregation --- Dividing the Roles

llm-d physically separates a GPU pool dedicated to Prefill from one dedicated to Decode. When a Prefill node reads the prompt and passes the resulting KV cache to a Decode node over an ultra-fast network (NIXL), the Decode node focuses solely on token generation without interruption. The two pools can be **scaled out independently** according to workload characteristics. The effect is especially large for long-input workloads such as document summarization and RAG.

![](./media/image9.png)

Dividing the roles keeps answer generation from stalling

### KV Cache-Aware Routing --- Sending Requests to the Employee Who Knows

The second idea is routing. A typical load balancer sprays requests to any server in turn, but llm-d's scheduler remembers **which worker holds the KV cache for which conversation**. When a follow-up message or a RAG request referencing the same document arrives, it sends it to the worker that has already read that content and skips Prefill entirely. For workloads that repeat the same opening, such as multi-turn conversations and agents, the time to first response becomes noticeably faster.

![](./media/image10.png)

Requests go to the worker holding the cache, skipping Prefill

### Everything Comes Together on Kubernetes

All of this runs on Kubernetes standards. The entrance is the Inference Gateway, the brain is the cache-aware scheduler, and the hands and feet are the vLLM workers. If the Kubernetes layer of the 4-Layer architecture introduced in the June issue is already in place, llm-d can be layered on top of it as is, without a separate dedicated platform, which matters in practice.

![](./media/image11.png)

Composed of a gateway, a scheduler, and a pool of vLLM workers

### Deployment and Invocation

llm-d is not a Python library but a Kubernetes deployment. The flow is to install it with a Helm chart, declare the pool configuration, and call it through the API.

```bash
# ① 설치 — GPU 노드가 있는 Kubernetes 클러스터에 배포한다
git clone https://github.com/llm-d/llm-d-infra.git
cd llm-d-infra/quickstart
./llmd-infra-installer.sh --namespace llm-d
```

```yaml
# ② 설정 — Prefill/Decode 풀 구성을 선언한다 (values.yaml 개념 예시)
modelArtifacts:
  uri: "hf://Qwen/Qwen2.5-7B-Instruct"

prefill:                 # 프롬프트 읽기 전담 풀
  replicas: 2
decode:                  # 토큰 생성 전담 풀
  replicas: 4

routing:
  kvCacheAware: true     # 캐시 인지 라우팅 활성화
```

```python
# ③ 호출 — 클라이언트 코드는 vLLM 단독 구성일 때와 동일하다
from openai import OpenAI

client = OpenAI(
    base_url="http://<게이트웨이 주소>/v1",
    api_key="not-needed",
)
resp = client.chat.completions.create(
    model="Qwen/Qwen2.5-7B-Instruct",
    messages=[{"role": "user", "content": "llm-d를 한 문장으로 설명하면?"}],
)
print(resp.choices[0].message.content)
```

The third block is the one to note. Whether one server or 100 are running behind it, **the client code does not change**. The complexity of distribution is sealed behind the gateway, and the application team only has to look at a standard API.

## 04 Conclusion: Three Layers as One Operational Flow

No matter how finely you polish the software, if a GPU card is held exclusively, that efficiency is half meaningless.

That covers Layer 3 and Layer 2. What remains is the lowest layer, the physical GPU resources. A scene often seen in the field goes like this: a single PoC project and a single departmental test each hold an entire high-performance GPU, yet actual utilization is under 20%. However carefully vLLM uses the memory inside a card, it makes no difference if the card sits idle to begin with.

### The Remaining Layer --- Splitting the GPU Card Itself

NVIDIA MIG (Multi-Instance GPU) partitions a single GPU into up to seven independent instances. Because each instance has isolated memory and compute resources and does not interfere with the others, small models and test workloads can be allocated without waste.

![](./media/image12.png)

Split only as much as needed to fit the model size and purpose

### Xster and NAAO --- Operational Tools That Connect the Three Layers

NAMU AX's **Xster** and **NAAO Red Hat AI Enterprise** connect this MIG-based resource operation and model deployment into a single flow. Xster handles resource allocation, isolation, scheduling, and usage queries; the NAMU Agentic AI platform handles the model catalog and deployment; and the two axes exchange information in real time. The operator only has to follow six steps in the GUI.

| **Step**               | **What happens**                                |
|------------------------|----------------------------------------------|
| **① Select a model**        | Pick the model to serve from the catalog            |
| **② Select GPU conditions**    | Specify the required resource specification and MIG profile   |
| **③ Check and allocate resources** | Check available resources and assign instances     |
| **④ Deploy the model**        | Deploy the model onto the selected resources             |
| **⑤ Create an Endpoint**    | A vLLM-based inference Endpoint is created automatically  |
| **⑥ Check status**        | Monitor GPU usage and model status in real time |

Step ⑤ is where the two stories of this issue meet. When the operator presses the button, what comes up behind it is ultimately a **vLLM inference Endpoint**, and as scale grows, llm-d takes over the front end. The technologies explained in the preceding sections are compressed in the field into a single deployment flow like this.

### The Three-Layer Structure at a Glance

| **Layer** | **What gets split** | **Core technology** | **Effect** |
|-----------------|-------------------|--------------------|-----------------|
| **Layer 3 · Roles across GPUs** | Prefill/Decode and requests | llm-d | Stable latency · zero-downtime scaling |
| **Layer 2 · Memory inside a GPU** | KV cache | vLLM PagedAttention | Memory waste under 4% |
| **Layer 1 · Physical GPU resources** | GPU card | MIG · Xster | Idle resources eliminated · higher utilization |

The conclusion is simple. Making LLM inference efficient is not a matter of adopting any single technology but **a matter of getting the three layers to mesh together**. Optimize only one layer and the bottleneck remains in another. Conversely, when all three layers are aligned, the same assets can serve far more users without adding hardware.

And all of this inference runs inside the customer's own on-premises servers. The Private AI principle stated in the June issue, **zero external API calls and data leakage blocked at the source**, does not conflict with cost efficiency at the inference optimization stage; the two hold together.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>TAKEAWAY</strong></p>
<p>Split the GPU card (MIG), split the memory inside the GPU (vLLM), and split the roles among GPUs (llm-d). Efficient AI is complete when these three splits connect into one operational flow.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>
