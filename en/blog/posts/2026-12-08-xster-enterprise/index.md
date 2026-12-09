---
title: "Xster Enterprise: Running AI Infrastructure Efficiently"
description: An AI infrastructure Ops platform for sharing GPUs and handling everything from training to inference on a single screen
date: 2026-12-08
categories: [xster, gpu, mlops]
---

Once you bring in GPU servers, you soon run into three scenes. First, a single project holds an entire GPU. It actually uses only part of it, yet other researchers wait for their turn. Second, nobody knows who has put what on which GPU. No one can tell whether something is safe to delete, so nothing gets cleaned up. Third, every owner deploys differently. Some use commands, some use scripts, and some use handwritten documents, and when the owner changes, the method disappears with them.

Xster Enterprise (hereafter Xster) started from these three scenes. It lets you share GPUs, queue jobs, and standardize deployment on a single screen. It is the AI infrastructure operations platform that NamuAX has just released.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Xster Enterprise at a glance</strong></p>
<p><strong>What</strong> — An operations platform that lets many people share a single GPU server. It brings resource allocation, training, model deployment, inference, and operations management together in one web portal.</p>
<p><strong>How</strong> — GPUs are allocated either as whole units or as MIG slices. Queues and usage limits decide turns and shares.</p>
<p><strong>How far</strong> — Today it supports a single GPU server, and each job is allocated one GPU or one MIG slice. Environments that cluster multiple servers or use multiple GPUs for one job are not yet supported.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 01 Xster Overview --- It Lends GPUs to Jobs, Not Servers

Xster lends GPUs by **job**, not by server. When a job finishes or its allotted usage time runs out, the GPU returns to the shared pool. Because no one holds on to it indefinitely, the next person can pick it up.

The portal is all users see. Underneath it, Xster queues jobs, allocates GPUs and MIG slices, and enforces limits. Xster currently runs on Kubernetes deployed on a single GPU server, and serves LLMs with vLLM.

![Xster architecture layers](./media/image1.png)

### The menu order is the work order

The menu has four groups and ten items. They are arranged in the order of viewing status, creating, and managing.

| **Group** | **Menu** | **What it does** |
|--------------|--------------------------|---------------------------------|
| **Dashboard** | Dashboard | Shows job counts, GPU usage, recent jobs, and per-user usage |
| **LLM** | Model Deployment · Test Chat | Loads an LLM onto a GPU to create an Endpoint, then lets you chat with it right away to check responses |
| **ML / DL** | Training · Inference · Training Code | Register training code and train, then deploy the results as an inference service |
| **Operations** | Queue Management · Monitoring · All Inference Services · Usage Limits | Watch waiting jobs and resource status, and set per-user limits |

The dashboard gathers the jobs of all users. On one screen you can see what is running, how many resources remain, and who used which GPU slice and when.

![Xster dashboard screen](./media/image2.png)

## 02 Sharing GPUs --- One Card, One Slice, and an Overall Cap

MIG (Multi-Instance GPU) is an NVIDIA technology that divides one GPU into several isolated slices. Xster allocates a whole GPU to large models and a single MIG slice to small jobs. It then bounds training, LLM deployment, and ML inference together under a **service account GPU quota**.

![Comparison of whole-GPU allocation and MIG slice allocation](./media/image3.png)

The screen in FIG 2 shows this structure as it is. The server has two GPUs. On GPU 0, Qwen3.8-27B-FP8 uses an entire card, and GPU 1 is divided into four 1g.24gb slices, one of which is running ML inference.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Quota is counted in slices</strong></p>
<p>Xster counts one MIG slice as one GPU. In FIG 2, one LLM deployment and one ML inference are running, so the quota is full at 2 / 2. Even though three MIG slices remain, a new job waits in the queue.</p>
<p>To use all the slices, you must set the quota by adding up slices rather than the number of GPUs. For this server, the basis is 5: one regular GPU plus four slices.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 03 Workflow --- Deploy, Train, and Give Back

Jobs follow two tracks. The LLM track picks an open-source model and serves it, while the ML/DL track registers code and trains it directly.

![LLM and ML workflows](./media/image4.png)

### LLM: deploy and chat right away

When you choose a model and GPU conditions, Xster checks the remaining resources and quota, then starts a vLLM container. Once deployment finishes, an Endpoint that you can call through the API is created, and the portal's test chat lets you check response quality and speed immediately. In-house applications and NAA agents call the model through this Endpoint.

Matching model size to the GPU matters. A 27B-class FP8 model gets one regular GPU, while a small model goes onto a MIG slice.

### ML/DL: from training to inference under one name

Once you register training code, anyone can run it the same way. The name given to a training job carries through to inference. In the example, a cat/dog image classifier finishes training on one MIG slice and is then deployed as an inference service of the same name.

| **Status** | **Meaning** |
|---------------|---------------------------------------------------------|
| **Completed** | Training has finished. The result can be deployed as an inference service |
| **Ready** | The inference service is up and can accept requests |
| **Available** | The LLM Endpoint is in service |
| **Time expired** | The allotted usage time ended and the resources were returned. This is not an error |

## 04 Operations --- Who, How Much, and Until When

Disputes arise over shared GPUs because there are no rules. Administrators set and monitor the rules using four operations menus.

- **Queue Management** --- Check and tidy up the training and inference jobs waiting for resources to free up

- **Monitoring** --- View GPU usage and the status of running jobs

- **All Inference Services** --- Look up even inference jobs created outside Xster in one place

- **Usage Limits** --- Set how many training and ML inference jobs each user can run at the same time

Limits are given by tier. In the test environment, administrators have no limit, and a basic user can run up to one training job and one ML inference job at a time. The limit **also counts waiting jobs**. This is to prevent someone from queuing up first and monopolizing resources.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Three things to check right after adoption</strong></p>
<p>When the limit is full, does a new job go to the queue?</p>
<p>When one MIG slice is used, does the quota drop by one GPU?</p>
<p>After the usage time ends, do the resources return to the shared pool?</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 05 Supported Scope --- What Works Now and What Doesn't

Xster today is built for environments where several people share one server. University lab shared servers, public and testing institutions that run equipment on closed networks, and organizations with many in-house PoCs are good first candidates.

| **What works now** | **What doesn't yet** |
|------------------------------------|------------------------------------|
| **One NVIDIA GPU server that supports MIG** | Clusters of multiple servers |
| **One GPU or one MIG slice per job** | Training and large-model serving across multiple GPUs |
| **vLLM-based LLM deployment, test chat, Endpoint** | Distributed inference and routing across multiple instances |
| **Training code registration, training, ML inference deployment** | Accelerators other than GPUs |
| **Queue, monitoring, quota, usage limits** | Deployment to edge devices and retraining |

## 06 Direction --- Widening the Scope with the Same Operating Model

Xster has one direction. It keeps the operating model of portal, queue, and usage limits as is, and widens the range of resources and jobs handled underneath. The aim is for what you learn now to carry over after the environment grows.

- **Scale** --- Moving from sharing a single server toward using multiple servers and multiple GPUs as one resource

- **Accelerator neutrality** --- Not stopping at GPUs, but aiming to handle many kinds of accelerators, such as NPUs, on the same screen

- **Field** --- Envisioning a structure where models trained centrally are used in the field and improve again with field data

- **Agents** --- Going beyond serving models to become a foundation for running and observing agents safely

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>What to look at first when scaling</strong></p>
<p>In results measured by the AI Division on four H200 GPUs, replacing the router with the open-source llm-d raised the peak throughput that met the quality target (goodput) from 2.81 to 4.09 req/s, a 46% increase. This value came from a workload in which requests share a large portion of their prefix.</p>
<p>Not every feature was a gain. The same server has no NVLink or RDMA, so the goodput of the configuration that separates prefill and decode was 0. When widening to multiple GPUs, check the connections between GPUs first.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 07 Conclusion --- Share First, Before Buying More

The problem Xster solves is clear: letting many people use the GPUs they already have without fighting over them. It divides them into MIG slices, sets turns with a queue, and takes them back when the usage time ends. The deployment method stays in the portal, not in an owner's memory.

For now, it covers up to one server. If you first establish the sharing rules within this scope, you can widen them the same way as the resources you handle grow. Xster can be used either as an all-in-one appliance installed together with a GPU server (Xster Appliance) or as software installed on servers you already own. Combined with the agent platform NAA, it becomes NAAX.

**Contact** --- www.namuax.com

### References

NamuAX AI Division, "llm-d: Start with the Router Before Adding GPUs" (TECH News Letter, November 2026)

NVIDIA, Multi-Instance GPU User Guide (docs.nvidia.com/datacenter/tesla/mig-user-guide)

llm-d project (llm-d.ai) · vLLM project (docs.vllm.ai)
