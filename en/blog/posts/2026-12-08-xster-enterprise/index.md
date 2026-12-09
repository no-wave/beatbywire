---
title: "Xster Enterprise: Running AI Infrastructure Efficiently"
description: An AI infrastructure Ops platform that shares GPUs and handles everything from training to inference on a single screen
date: 2026-12-08
categories: [xster, gpu, mlops]
---

Once you bring in a GPU server, you soon run into three scenes. First, one project holds an entire GPU. It actually uses only part of it, yet other researchers wait their turn. Second, nobody knows who has put what on which GPU. No one can tell whether anything is safe to delete, so no one cleans up. Third, every person in charge deploys differently. Some use commands, some use scripts, and some use handwritten documents, and when the person in charge changes, the method disappears with them.

Xster Enterprise (hereafter Xster) started from these three scenes. It shares GPUs, lines up jobs in a queue, and standardizes deployment on a single screen. It is the AI infrastructure operations platform that Namuax has just released.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Xster Enterprise at a glance</strong></p>
<p><strong>What</strong> — An operations platform that lets many people share a single GPU server. It brings resource allocation, training, model deployment, inference, and operations management together in one web portal.</p>
<p><strong>How</strong> — GPUs are allocated either one whole card at a time or as MIG slices. A queue and usage limits decide turns and shares.</p>
<p><strong>How far</strong> — Today it supports one GPU server and allocates one GPU or one MIG slice per job. Environments that combine multiple servers or use multiple GPUs for a single job are not yet supported.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 01 Xster Overview — Lending GPUs to Jobs, Not Servers

Xster lends GPUs by **job**, not by server. When a job ends or its allotted usage time runs out, the GPU returns to the shared pool. Because no one holds on to it indefinitely, the next person can pick it up.

Users see only the portal. Underneath it, Xster queues jobs, allocates GPUs and MIG slices, and applies limits. Xster currently runs on Kubernetes deployed on a single GPU server and serves LLMs with vLLM.

![Xster architecture layers](./media/image1.png)

### Menu order follows work order

There are ten menus in four groups, arranged in the order of viewing status, creating, and managing.

| **Group** | **Menu** | **What it does** |
|--------------|--------------------------|---------------------------------|
| **Dashboard** | Dashboard | Shows job counts, GPU usage, recent jobs, and per-user usage |
| **LLM** | Model Deployment · Test Chat | Loads an LLM onto a GPU to create an Endpoint, then lets you chat with it right away to check responses |
| **ML / DL** | Training · Inference · Training Code | Registers training code and trains, then deploys the result as an inference service |
| **Operations** | Queue Management · Monitoring · All Inference Services · Usage Limits | Tracks waiting jobs and resource status, and sets per-user limits |

The dashboard gathers every user's jobs. On one screen you can see what is running, how many resources remain, and who used which GPU slice and when.

![Xster dashboard screen](./media/image2.png)

## 02 Sharing GPUs — One Card, One Slice, and an Overall Cap

MIG (Multi-Instance GPU) is an NVIDIA technology that divides one GPU into several isolated slices. Xster allocates a whole GPU to a large model and a single MIG slice to a small job. It then ties training, LLM deployment, and ML inference together under one cap, the **service account GPU quota**.

![Whole-GPU allocation versus MIG slice allocation](./media/image3.png)

The screen in FIG 2 shows this structure as it is. The server has two GPUs. On GPU 0, Qwen3.8-27B-FP8 uses a whole card, while GPU 1 is divided into four 1g.24gb slices, one of which is running ML inference.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Quota is counted in slices</strong></p>
<p>Xster counts one MIG slice as one GPU. In FIG 2, one LLM deployment and one ML inference are running, so the quota is full at 2 / 2. Even though three MIG slices remain, a new job waits in the queue.</p>
<p>To use all the slices, you must add up slices rather than GPU cards when setting the quota. For this server, the baseline is 5: one regular GPU plus four slices.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 03 Workflow — Deploy, Train, and Return

Jobs follow one of two paths. The LLM path picks an open-source model and serves it. The ML/DL path registers your own code and trains it.

![LLM and ML workflows](./media/image4.png)

### LLM: deploy and chat right away

Once you choose a model and GPU requirements, Xster checks the remaining resources and the quota, then starts a vLLM container. When deployment finishes, an Endpoint is created that you can call through the API, and you can check response quality and speed right away in the portal's test chat. In-house applications and NAA agents call the model through this Endpoint.

Matching model size to GPU matters. A 27B-class FP8 model gets one regular GPU, and a small model goes onto a MIG slice.

### ML/DL: from training to inference under one name

Once you register training code, anyone can run it the same way. The name given to training carries through to inference. In the cat-and-dog image classification example, training finishes on a single MIG slice, and the result is then deployed as an inference service with the same name.

| **Status** | **Meaning** |
|---------------|---------------------------------------------------------|
| **Completed** | Training is done. The result can be deployed as an inference service |
| **Ready** | The inference service is up and can accept requests |
| **Available** | The LLM Endpoint is in service |
| **Time expired** | The allotted usage time passed and the resources were returned. This is not an error |

## 04 Operations — Who, How Much, and Until When

Disputes over shared GPUs arise because there are no rules. Administrators set and monitor the rules through four operations menus.

- **Queue Management** — Check and tidy training and inference jobs waiting for resources to free up

- **Monitoring** — View GPU usage and the status of running jobs

- **All Inference Services** — Look up, in one place, even inference jobs created outside Xster

- **Usage Limits** — Set, per user, how many training and ML inference jobs can run at the same time

Limits are given by tier. In the test environment, administrators have no limit, and a default user can run one training job and one ML inference job at a time. The limit **also counts waiting jobs**. This prevents someone from queuing up in advance and monopolizing resources.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Three things to check right after adoption</strong></p>
<p>When the limit is full, does a new job go to the queue?</p>
<p>When a MIG slice is in use, does the quota drop by one?</p>
<p>After the usage time ends, do the resources return to the shared pool?</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 05 Supported Scope — What Works Now and What Doesn't

Xster today is built for environments where several people share one server. Shared servers in university labs, public and testing institutions that operate equipment in closed networks, and organizations with many in-house PoCs are good first candidates.

| **What works now** | **What doesn't yet** |
|------------------------------------|------------------------------------|
| **One NVIDIA GPU server that supports MIG** | Clusters of multiple servers |
| **One GPU or one MIG slice per job** | Training and large-model serving across multiple GPUs |
| **vLLM-based LLM deployment, test chat, Endpoint** | Distributed inference and routing across multiple instances |
| **Training code registration, training, ML inference deployment** | Accelerators other than GPUs |
| **Queue, monitoring, quota, usage limits** | Deployment to edge devices and retraining |

## 06 Direction — Widening the Scope with the Same Operating Model

Xster has one direction. It keeps the operating model of portal, queue, and usage limits as it is, and widens the range of resources and jobs handled underneath. The goal is for what you learn now to carry over after the environment grows.

- **Scale** — Moving from sharing a single server toward using multiple servers and GPUs as one pool of resources

- **Accelerator neutrality** — Not stopping at GPUs, but aiming to handle many kinds of accelerators, such as NPUs, on the same screen

- **Field** — Envisioning a structure in which models trained centrally are used in the field and improve again with field data

- **Agents** — Going beyond serving models to become a foundation for running and observing agents safely

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>What to look at first when scaling up</strong></p>
<p>In measurements the AI Division made on four H200s, replacing the router with the open-source llm-d raised peak goodput, the throughput that meets quality targets, by 46%, from 2.81 to 4.09 req/s. This value came from a workload in which requests share long prefixes.</p>
<p>Not every feature helped. The same server has no NVLink or RDMA, so goodput for the configuration that separates prefill and decode was 0. When scaling to multiple GPUs, check the connections between GPUs first.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 07 Conclusion — Share Before You Buy More

The problem Xster solves is clear: letting many people use the GPUs you already have without fighting over them. It divides GPUs into MIG slices, lines up turns with a queue, and takes resources back when the usage time ends. The deployment method lives in the portal, not in someone's memory.

For now, the scope is one server. If you first establish sharing rules within this scope, you can extend them the same way as the resources you manage grow. Xster is available both as an all-in-one appliance installed together with a GPU server (Xster Appliance) and as software installed on servers you already own. Combined with the agent platform NAA, it becomes NAAX.

**Contact** — <https://www.namuax.com>

## References

* Namuax AI Division, "llm-d: Start with the Router Before Adding GPUs" (TECH News Letter, November 2026)

* NVIDIA, Multi-Instance GPU User Guide (<https://docs.nvidia.com/datacenter/tesla/mig-user-guide>)

* llm-d project (<https://llm-d.ai>) · vLLM project (<https://docs.vllm.ai>)
