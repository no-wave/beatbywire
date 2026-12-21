---
title: Looped Transformer, a 4B Language Model That Runs the Same Layers Four Times for Deeper Computation
description: Introducing Xster-Looped Transformer, a looped language model that replaces the middle layers of a pretrained model with a repeated block
date: 2026-12-21
categories: [xster, looped-transformer, llm]
---

Xster Enterprise (hereafter Xster) is NamuAX's Kubernetes-based platform for operating AI infrastructure. We gave the language model released here the Xster name because we intend to connect the Looped Transformer with Xster and grow the two into a single project. Kubernetes adds resources when work piles up and removes them when things are quiet. Looped transformers work in a similar way. The number of times a block of layers is run can be chosen at inference time, so we can picture a model that spends more computation on hard questions and less on easy ones. A platform that uses resources as needed and a model that uses computation as needed come together under one name. For now, though, Xster-Loop is not actually integrated with Xster. This post introduces the first model we built in preparation for that integration.

The surest way to make a language model smarter is to make it bigger. Stacking more layers and widening them raises performance, but parameters and memory grow along with it. The looped transformer takes a different path. Instead of stacking new layers, it passes the input through an existing block of layers several times. It keeps the parameters fixed and increases only the computational depth. Ouro is one example of a model trained with a loop structure from scratch.

Training from scratch takes trillions of tokens. So we replaced the middle 18 layers of the well-trained **Qwen3-4B-Base** with a single repeated block and trained on 26.2B (26.2 billion) more tokens. The model retrofitted this way is **Xster-Loop-4B-ko10**.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th style="text-align: left;"><p><strong>Xster-Loop at a glance</strong></p>
<p><strong>Architecture</strong> — Layers 9–26 of Qwen3-4B-Base (36 layers) are merged into one repeated block, and the iterations are linked by a 4-stream mHC. It adds 24 parameters.</p>
<p><strong>Release</strong> — Hugging Face namuax/Xster-Loop-4B-ko10 plus 3 others, Apache-2.0</p>
<p><strong>Training</strong> — 26.2B tokens (90% English FineWeb-Edu, 10% Korean FineWeb-2), 8 NVIDIA B300 GPUs</p>
<p><strong>Performance</strong> — With 4 loops (r=4), English average 70.7 → 71.7 and Korean average 54.4 → 54.8 relative to the base model (our own measurements)</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

### Why Retrofit

Most loop-model research trains small models from scratch. But in practice the starting point is an already pretrained public model. So there are two things we really want to know: whether converting a well-trained model into a loop model preserves its original abilities, and whether looping adds anything. This work answers those questions at the 4B scale.

The answer is only half positive. The English and Korean averages exceeded the base model, and were also higher than a control that spent the same training compute without looping. But on tasks that require following several steps, looping did not help. We have no evidence yet to say that Xster-Loop has become a "model that thinks more deeply." We cover this in detail in Section 6.

### The Underlying Methodology: Where to Put the Repetition

Xster-Loop came out of the looped transformer research carried out by the AI Division. The research asked where to place the computation spent on inference, and examined four methodologies that drew attention in 2026. The common keyword is repetition (recursion). Looped transformers repeat layers, RLM repeats model calls, and WSP repeats weight edits. FIG 1 summarizes where each of the four methodologies repeats.

![](./media/image1.png)

- **Looped Transformer** --- Passes the same block of layers through several times to gain computational depth without adding parameters. The number of loops can be chosen at inference time. It is the backbone of Xster-Loop.

- **mHC** --- Widens the residual flow into several streams and constrains the matrix that mixes the streams so that its rows and columns each sum to 1, which stabilizes training. Xster-Loop links one iteration to the next this way (Section 2).

![](./media/image2.png)

- **RLM (Recursive Language Model)** --- Instead of reading a long input all at once, it keeps the input as a variable in a Python REPL, and the model writes code to inspect pieces and, when needed, calls itself or a smaller model again. It repeats outside the model.

- **WSP (Weight-Space Programming)** --- Without gradient descent, a language model reads and edits the weights of another model. It changes a model by editing instead of training.

Of these, the ones applied directly to Xster-Loop are the looped transformer and mHC. RLM and WSP were covered in other branches of the same research. In the RLM branch, we compared whether to spend the same computation on iteration inside the model or on recursive calls outside it, and we also tested Xster-Loop as a sub-model within RLM. In the WSP branch, we used WSP to edit the per-loop routers of an MoE model that had loops attached without training.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th style="text-align: left;"><p><strong>Results from the other branches</strong></p>
<p><strong>RLM</strong> — Strong on the task of finding a single fact in a long document. But this held only for models trained the RLM way; a model that had not been trained that way and was placed in the RLM framework had low accuracy. On tasks that require following several steps in a chain, it was lower than a regular model of the same size as the input grew longer.</p>
<p><strong>RLM + small models</strong> — When the root was a model trained with RLM, accuracy stayed almost the same even when sub-calls were handed to 1–3B small models. But sub-calls account for only a small share of total computation, so the computation saved was around 5–25%.</p>
<p><strong>WSP</strong> — On three MoE models, router editing did not beat the training-free baseline. LLM editing, random editing, and deterministic editing all matched the baseline's accuracy to within 0.3 points.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 01 Xster-Loop Overview: Rewriting Layers Instead of Stacking Them

In a regular transformer, the input passes through each layer once. Xster-Loop leaves the first 9 layers and the last 9 layers as they are, and groups the middle 18 layers into a **repeated block** that is run r times. r is chosen at inference time with set_loops().

| **Item**               | **Qwen3-4B-Base** | **Xster-Loop-4B-ko10** |
|:-----------------------|:------------------|:-----------------------|
| **Parameters**           | 4.0B              | 4.0B (+24)             |
| **Layer passes (r=4)** | 36                | 9 + 18×4 + 9 = 90      |
| **Compute per query**      | 1×              | about 2.36× (r=4)        |
| **Training context length**     | 32K               | 2,048 tokens              |

The retrofit starts from outputs identical to the base model. Because mHC is initialized to values equivalent to the identity, the r=1 model before training performs the same computation as the base model. Training is a process of gradually moving away from this starting point so that the model becomes accustomed to looping.

![Xster-Loop architecture: 9 front layers, an 18-layer repeated block run r times, 9 back layers](./media/image3.png)

## 02 How It Works: Four Streams and the Repeated Block

If you simply run the same layers several times, the representation tends to drift in one direction or the values tend to grow as you repeat. So Xster-Loop places an **mHC (manifold-constrained hyper-connections)** between iterations.

- **Replicate** --- The representation entering the repeated block is replicated into four streams. The streams are kept in FP32.

- **Read** --- At each iteration, the four streams are combined by a weighted average and fed into the 18 layers.

- **Write and mix** --- The change in the layers' output is split and added to the four streams, and the streams are mixed with a 4×4 matrix normalized (Sinkhorn) so that its rows and columns each sum to 1. Thanks to this normalization, the magnitude of the stream average is preserved even as iterations increase.

- **Output** --- When the last iteration ends, the average of the four streams is passed to the last 9 layers.

The learned values are the 4×4 mixing matrix, 4 read weights, and 4 write weights, 24 in total. In this training run, we fixed the mixing matrix at its initial value and trained only the read and write weights.

During generation, a separate KV cache is kept for each iteration. This is because even for the same layer, the keys and values of the first iteration differ from those of the fourth. We also confirmed that generation with the cache and generation recomputed from scratch without the cache produce the same tokens. In exchange, the KV cache memory of the repeated block grows by a factor of r.

## 03 Training: A Curriculum That Increases the Number of Loops

Training with r=4 from the start would begin from a point too far from the base model. So we increased the number of loops in stages. The full 114,441 steps were divided into four phases, and each step is 128 sequences of 2,048 tokens (262,144 tokens).

| **Phase**  | **Share**   | **Loops**                       |
|:----------|:-----------|:------------------------------------|
| **Phase 1** | first 30%   | r=1                                 |
| **Phase 2** | next 30%   | r=2                                 |
| **Phase 3** | next 30% | r=4 ← released checkpoint (step 100,000) |
| **Phase 4** | last 10% | alternating r=1 and r=4                  |

The model adapts to the r it is currently being trained with. When the r=4 phase begins, the r=4 score rises and the r=1 score drops sharply. In the final alternating phase, r=1 recovers while the r=4 and Korean scores dip slightly.

### Why We Mixed in 10% Korean

A 4B model trained with the same setup on 30B (30 billion) tokens of English only reached an English average of 71.6, but its Korean average collapsed from 54.4 to 31.6. Before training, we set the criterion that "the Korean average must not fall below the base model." The only 4B model that cleared this criterion is this one, trained with Korean mixed in.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th style="text-align: left;"><p><strong>How we chose the released checkpoint</strong></p>
<p>The released checkpoint is not the last step but <strong>step 100,000 (about 26.2B tokens)</strong>. In the full evaluation, it scored higher than the last step (English 71.1, Korean 51.0) in both English and Korean.</p>
<p>Because the checkpoint was chosen by looking at evaluation scores, the scores below include some selection effect. Also, because this checkpoint came from the r=4 phase, it is <strong>for r=4 only</strong>.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 04 Benchmarks: Comparison with the Base Model and a Same-Compute Control

There are two points of comparison. One is the base model, Qwen3-4B-Base. The other is the **control**, a model with the same structure and data but trained without looping (r=1), with its training compute (FLOPs) matched to the full training of the loop model. The control spends the compute that would go to looping on seeing more data instead (48.4B tokens). If we beat the control, we can say the improvement came from "spending it on looping" rather than from "spending more compute."

Evaluation used lm-evaluation-harness (batch size 32, max length 4,096). We measured it ourselves by loading the released Hugging Face files as they are.

Scores by task are in the table below.

| **Task** | **Qwen3-4B-Base** | **Xster-Loop (r=4)** | **Control (r=1)** |
|:---------------------|:---------------|:-----------------|:---------------|
| **MMLU** | 71.2 | 67.8 | 64.9 |
| **ARC-Easy** | 76.1 | 79.8 | 79.7 |
| **ARC-Challenge** | 51.6 | 57.2 | 55.7 |
| **PIQA** | 77.7 | 79.0 | 78.7 |
| **WinoGrande** | 70.6 | 68.5 | 66.5 |
| **HellaSwag** | 73.7 | 74.0 | 73.3 |
| **GSM8K** | 74.1 | 75.7 | 63.2 |
| **KMMLU** | 50.0 | 44.3 | 41.8 |
| **HAE-RAE** | 58.9 | 65.4 | 60.1 |
| **English average (top 7)** | **70.7** | **71.7** | **68.9** |
| **Korean average (bottom 2)** | **54.4** | **54.8** | **51.0** |

![Accuracy by task: base model, Xster-Loop (r=4), same-compute control (r=1)](./media/image4.png)

Looking only at the averages, everything went up, but by task some went up and some went down.

- **Tasks that went up** --- ARC-Challenge (+5.6), HAE-RAE (+6.5), ARC-Easy (+3.7), GSM8K (+1.6). These are reasoning problems and Korean vocabulary and commonsense problems.

- **Tasks that went down** --- KMMLU (−5.7), MMLU (−3.4), WinoGrande (−2.1). On tasks that test knowledge, scores fell during continued pretraining, and looping did not make up for it.

- **Compared with the control** --- Higher by +2.8 in English and +3.8 in Korean. The gap is largest on GSM8K (75.7 vs. 63.2). On these benchmarks, spending the same compute on looping worked better than spending it on seeing more data.

Scores re-measured with the converted files matched the scores measured during training to within 0.6 points per task, and the English and Korean averages were identical. However, this is only the fluctuation from re-measuring the same model. If training were repeated, scores could move more, so differences of around 1 point in the averages should be read with caution.

## 05 Usage Guide: From Loading to Changing the Number of Loops

### STEP 1. Install

transformers 5.25 or later and PyTorch are required.

```bash
pip install "transformers>=5.25" torch accelerate
```

### STEP 2. Load and Generate

The repeated block is not part of the standard Qwen3 architecture, so trust_remote_code=True is required. The code that runs in this case is a single file in the repository, modeling_loop_qwen3.py. It uses only PyTorch with no external communication, but we recommend reading this file once before loading.

```python
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

repo = "namuax/Xster-Loop-4B-ko10"
tok = AutoTokenizer.from_pretrained(repo, trust_remote_code=True)
model = AutoModelForCausalLM.from_pretrained(
    repo, trust_remote_code=True, dtype=torch.bfloat16).cuda()
model.set_loops(4)   # 공개 체크포인트는 r=4로 쓴다

ids = tok("대한민국의 수도는", return_tensors="pt").input_ids.cuda()
out = model.generate(ids, max_new_tokens=40, do_sample=False)
print(tok.decode(out[0], skip_special_tokens=True))
```

Running it continues the sentence as follows.

```text
대한민국의 수도는 서울이다. 서울은 대한민국의 정치, 경제, 문화, 교통의 중심지로,
대한민국의 수도로서의 역할을 수행하고 있다. 서울은
```

### STEP 3. Try Changing the Number of Loops

You can change r with set_loops(). However, because the released checkpoint came from the r=4 phase, lowering r speeds things up but makes the output much worse. If you feed in the same prompt and change only r, the difference is immediately visible.

```text
[r=1] 대한민국의 수도는 서울이지만, 그 역사의 시작은 부로. 부로의 역사가 …(깨진 글자가 이어짐)
[r=2] 대한민국의 수도는 서울이다. 서울은 대한민국의 수도이자, 대한민국의 행정구역 중
      가장 큰 도지사직을 갖는 …
[r=4] 대한민국의 수도는 서울이다. 서울은 대한민국의 정치, 경제, 문화, 교통의 중심지로, …
```

The speeds measured on a single B300 GPU are shown in FIG 4. The absolute generation speeds are low because they are based on the default transformers implementation. A serving engine raises them substantially, but the ratios across r stay similar.

![Input processing time and generation speed by number of loops r](./media/image5.png)

### STEP 4. Reproduce the Scores Yourself

Just pass the loaded model to lm-evaluation-harness as is.

```python
import lm_eval
from lm_eval.models.huggingface import HFLM

lm = HFLM(pretrained=model, tokenizer=tok, batch_size=32, max_length=4096)
res = lm_eval.simple_evaluate(model=lm, tasks=["arc_challenge", "gsm8k", "haerae"])
print(res["results"])
```

### The Four Models

We have uploaded four models to the NamuAX account on Hugging Face (<https://huggingface.co/namuax/models>). Apart from the main model, they are for comparison and research.

| **Model** | **Hugging Face** | **Role** |
|:---------------------|:-------------------------|:------------------------|
| **Xster-Loop-4B-ko10** | namuax/Xster-Loop-4B-ko10 | Main model. English and Korean, r=4 |
| **Xster-Loop-1.7B-10B** | namuax/Xster-Loop-1.7B-10B | 1.7B English-only, r=4. Korean is lower than the base model |
| **Xster-Loop-4B-ko10-R1-cm** | namuax/Xster-Loop-4B-ko10-R1-cm | Same-compute control (r=1) for the main model, for research |
| **Xster-Loop-1.7B-15B-R1-cm** | namuax/Xster-Loop-1.7B-15B-R1-cm | Same-compute control (r=1) for the 1.7B model, for research |

## 06 Four Things to Know Before Using It

There are four things you should know before using Xster-Loop.

- **Inference cost** --- At r=4, compute per query is about 2.36× that of r=1. In measurements as well, processing a 2,048-token input took 2.4× as long, and the KV cache memory of the repeated block grows 4×. Nor can you reduce r to save cost, because the released checkpoint is for r=4 only.

- **Deep reasoning** --- On a synthetic task where the answer requires following several steps (a copy chain that traces a variable's value through 2–4 steps in context), the same-compute control (r=1) scored 7–8 points higher than the loop model (r=4) (average over depths 2–4, based on the last checkpoint). The released step 100,000 was also lower than or equal to a model trained on the same number of tokens with r=1. On the 1.7B model, the loop model won instead. Even though the benchmark averages rose, we cannot say that looping produced "deeper reasoning."

- **Context length** --- It was trained only on 2,048-token sequences. On a task of finding one fact in a 3,500-token document, accuracy fell to 0.44 (1.00 for the base model). To handle long documents, it would need to be retrained on longer sequences.

- **Base model** --- This is a base model that has not been tuned to follow instructions or hold conversations. It is a model that continues text, so using it for chat or in a service requires instruction tuning (SFT).

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th style="text-align: left;"><p><strong>When reading the Korean scores</strong></p>
<p>The Korean average is the mean of two tasks, KMMLU and HAE-RAE. In this model, the two tasks moved in opposite directions. HAE-RAE rose 6.5 points and KMMLU fell 5.7 points.</p>
<p>The 0.4-point rise in the average is the result of the two changes nearly canceling out. So it is more accurate to read this as "mixing in Korean during training preserved Korean ability" than as "Korean got better."</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 07 Conclusion: Rewriting Instead of Stacking

We replaced the middle layers of a public 4B model with a repeated block and trained on 26.2B more tokens, producing a loop model whose English and Korean averages are both higher than the base model. They are also higher than a control that spent the same training compute without looping. But we could not confirm at 4B the expectation that looping produces deep reasoning, and the price was a 2.4× increase in inference compute.

Going forward, we plan to work with Xster to test a serving setup that selects the number of loops according to query difficulty and cluster load. For that, we first need a checkpoint that works evenly across multiple values of r. We will also continue working on retraining with longer sequences to lift the context-length limit, and on instruction tuning to build a model that can actually hold conversations. If you would like to try the loop model yourself or discuss integration with Xster, please get in touch below.

**Contact** --- [www.namuax.com](https://www.namuax.com)

## References

* Xster-Loop models (<https://huggingface.co/namuax>) --- Xster-Loop-4B-ko10, Xster-Loop-1.7B-10B, Xster-Loop-4B-ko10-R1-cm, Xster-Loop-1.7B-15B-R1-cm
* Qwen Team, Qwen3-4B-Base model card (<https://huggingface.co/Qwen/Qwen3-4B-Base>)
* HuggingFaceFW, FineWeb-Edu (<https://huggingface.co/datasets/HuggingFaceFW/fineweb-edu>) · FineWeb-2 (<https://huggingface.co/datasets/HuggingFaceFW/fineweb-2>) datasets
* Recursive Language Models (<https://arxiv.org/abs/2512.24601>)
* Sparks of Weight-Space Programming (MIT, 2026-11) · Self-WSP (<https://arxiv.org/abs/2611.28833>) · Forward WSP (<https://arxiv.org/abs/2611.34612>)
* Ouro: Scaling Latent Reasoning via Looped Language Models (<https://arxiv.org/abs/2510.25741>)
* mHC: Manifold-Constrained Hyper-Connections (<https://arxiv.org/abs/2512.24880>)
* McLeish et al., Retrofitting loops onto pretrained models (<https://arxiv.org/abs/2511.07384>)
* EleutherAI, lm-evaluation-harness (<https://github.com/EleutherAI/lm-evaluation-harness>)
