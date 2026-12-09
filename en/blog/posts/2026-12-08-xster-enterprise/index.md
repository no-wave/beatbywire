---
title: "Xster Enterprise: Running AI Infrastructure Efficiently"
description: An AI infrastructure Ops platform that lets teams share GPUs and manage everything from training to inference on a single screen
date: 2026-12-08
categories: [xster, gpu, mlops]
---

Once you install a GPU server, you soon run into three scenes. First, a single project holds an entire GPU. It uses only part of it, yet other researchers wait their turn. Second, nobody knows who put what on which GPU. No one can tell whether it is safe to delete, so nothing gets cleaned up. Third, every owner deploys differently. Some use commands, some use scripts, some use handwritten documents, and when the owner changes, the method disappears with them.

Xster Enterprise (hereafter Xster) started from these three scenes. It shares GPUs, queues jobs, and standardizes deployment on a single screen. It is the AI infrastructure operations platform that NAMUA X has just released.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Xster Enterprise at a glance</strong></p>
<p><strong>What</strong> — An operations platform that lets many people share a single GPU server. It brings resource allocation, training, model deployment, inference, and operations management into one web portal.</p>
<p><strong>How</strong> — GPUs are allocated either as whole units or as MIG slices. Queues and usage limits decide turns and shares.</p>
<p><strong>How far</strong> — It currently supports a single GPU server, and each job is allocated one GPU or one MIG slice. Environments that combine multiple servers or use multiple GPUs per job are not yet supported.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 01 Xster Overview — Lending GPUs to Jobs, Not Servers

Xster lends GPUs by **job**, not by server. When a job finishes or its allotted time runs out, the GPU returns to the shared pool. No one holds on to it indefinitely, so the next person can pick it up.

Users see only the portal. Underneath, Xster queues jobs, allocates GPUs and MIG slices, and enforces limits. Xster currently runs on Kubernetes on a single GPU server and serves LLMs with vLLM.

![Xster architecture layers](./media/image1.png)

### The Menu Order Follows the Work Order

The menu has four groups and ten items, arranged in the order of viewing status, creating, and managing.

| **Group** | **Menu** | **What it does** |
|--------------|--------------------------|---------------------------------|
| **Dashboard** | Dashboard | Shows job counts, GPU usage, recent jobs, and usage per user |
| **LLM** | Model Deployment · Test Chat | Loads an LLM onto a GPU to create an Endpoint, then lets you chat with it right away to check responses |
| **ML / DL** | Training · Inference · Training Code | Registers training code to run training, then deploys the results as an inference service |
| **Operations** | Queue Management · Monitoring · All Inference Services · Usage Limits | Tracks waiting jobs and resource status, and sets per-user limits |

The dashboard gathers the jobs of all users. You can see on one screen what is running, how many resources remain, and who used which GPU slice and when.

![Xster dashboard screen](./media/image2.png)

## 02 Sharing GPUs — One Card, One Slice, and an Overall Cap

MIG (Multi-Instance GPU) is an NVIDIA technology that divides one GPU into several isolated slices. Xster allocates a whole GPU to a large model and a single MIG slice to a small job. It then caps everything together, training, LLM deployment, and ML inference, with the **service account GPU quota**.

![Whole-GPU allocation vs. MIG slice allocation](./media/image3.png)

The screen in FIG 2 shows this structure directly. The server has two GPUs. On GPU 0, Qwen3.8-27B-FP8 uses a whole card, and GPU 1 is split into four 1g.24gb slices, one of which runs ML inference.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>The quota is counted in slices</strong></p>
<p>Xster counts one MIG slice as one GPU. In FIG 2, one LLM deployment and one ML inference job are running, so the quota is full at 2 / 2. Even with three MIG slices left, a new job waits in the queue.</p>
<p>To use all the slices, you have to add up slices, not GPU cards, when setting the quota. For this server, the baseline is 5: one regular GPU plus four slices.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 03 Workflow — Deploy, Train, Return

Jobs follow two paths. The LLM path picks an open-source model and serves it. The ML/DL path registers code and trains it directly.

![LLM and ML workflows](./media/image4.png)

### LLM: Deploy and Chat Right Away

When you choose a model and GPU requirements, Xster checks the remaining resources and the quota, then starts a vLLM container. When deployment finishes, an Endpoint is created for API calls, and you can check response quality and speed right away in the portal's test chat. Internal applications and NAA agents call the model through this Endpoint.

Matching model size to GPU matters. A 27B-class FP8 model gets one regular GPU, while a small model goes onto a MIG slice.

### ML/DL: From Training to Inference Under One Name

Once you register training code, anyone can run it the same way. The name given to a training job carries through to inference. In the example, a cat/dog image classifier finishes training on one MIG slice and is then deployed as an inference service under the same name.

| **Status** | **Meaning** |
|---------------|---------------------------------------------------------|
| **Completed** | Training has finished. The result can be deployed as an inference service |
| **Ready** | The inference service is up and can receive requests |
| **Available** | The LLM Endpoint is in service |
| **Time expired** | The allotted usage time passed and the resources were returned. This is not an error |

## 04 Operations — Who, How Much, and Until When

Conflicts over shared GPUs arise because there are no rules. Administrators set and monitor the rules with four operations menus.

- **Queue Management** — Check and organize the training and inference jobs waiting for resources to free up

- **Monitoring** — View GPU usage and the status of running jobs

- **All Inference Services** — Look up, in one place, even the inference jobs created outside Xster

- **Usage Limits** — Set, per user, how many training and ML inference jobs can run at the same time

Limits are granted by tier. In the test environment, administrators have no limit, and basic users can run up to one training job and one ML inference job at a time. The limit **also counts waiting jobs**. This prevents someone from monopolizing resources by lining up in the queue first.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Three things to check right after adoption</strong></p>
<p>When the limit is full, does a new job go to the queue?</p>
<p>When a MIG slice is used, does the quota drop by one GPU?</p>
<p>After the usage time ends, do the resources return to the shared pool?</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 05 Supported Scope — What Works Now and What Doesn't

Xster is currently tuned for environments where several people share a single server. It is a good first fit for shared servers in university labs, public and testing institutions that run equipment on closed networks, and organizations with many internal PoCs.

| **What works now** | **What doesn't yet** |
|------------------------------------|------------------------------------|
| **A single NVIDIA GPU server that supports MIG** | Clusters that combine multiple servers |
| **One GPU or one MIG slice per job** | Training across multiple GPUs and large-model serving |
| **vLLM-based LLM deployment, test chat, Endpoint** | Distributed inference and routing across multiple instances |
| **Training code registration, training, ML inference deployment** | Accelerators other than GPUs |
| **Queues, monitoring, quotas, usage limits** | Deployment to edge devices and retraining |

## 06 Direction — Widening the Scope with the Same Operating Model

Xster has one direction. It keeps the operating model of portal, queues, and usage limits as it is, and widens the range of resources and jobs it handles underneath. The aim is for what users learn now to carry over after the environment grows.

- **Scale** — Moving from sharing a single server toward using multiple servers and multiple GPUs as one resource

- **Accelerator neutrality** — Going beyond GPUs to handle many kinds of accelerators, such as NPUs, on the same screen

- **Field** — Aiming for a structure in which models trained centrally are used in the field and improved again with field data

- **Agents** — Going beyond serving models to become a foundation for running and observing agents safely

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>What to look at first when scaling up</strong></p>
<p>In measurements on four H200s by the AI Division, swapping the router for the open-source llm-d raised peak goodput (throughput that meets quality targets) from 2.81 to 4.09 req/s, a 46% increase. This figure was obtained under a workload in which requests share a large part of their prefix.</p>
<p>Not every feature paid off. The same server has no NVLink or RDMA, so goodput for the configuration that separates prefill and decode was 0. When scaling to multiple GPUs, check the connections between GPUs first.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 07 Conclusion — Share Before You Buy More

The problem Xster solves is clear: letting many people use the GPUs they already have without fighting over them. It divides GPUs into MIG slices, orders turns with queues, and takes resources back when usage time ends. The deployment method lives in the portal, not in an owner's memory.

For now, the scope is one server. If you first establish sharing rules within this scope, you can extend them in the same way as the resources you manage grow. Xster is available both as an all-in-one appliance installed together with a GPU server (Xster Appliance) and as software installed on servers you already own. Combined with the agent platform NAA, it becomes NAAX.

**Contact** — www.namuax.com

### References

NAMUA X AI Division, "llm-d: Start with the Router Before Adding GPUs" (TECH News Letter, November 2026)

NVIDIA, Multi-Instance GPU User Guide (docs.nvidia.com/datacenter/tesla/mig-user-guide)

llm-d project (llm-d.ai) · vLLM project (docs.vllm.ai)
