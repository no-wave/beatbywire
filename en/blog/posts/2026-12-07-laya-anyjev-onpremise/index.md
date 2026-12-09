---
title: Applying Decision Models On-Premise with Laya and AnyJev
description: Measuring the three-stage Laya adoption path from the September issue with an on-premise SLM
date: 2026-12-07
categories: [decision-model, slm, on-premise]
---

In the September newsletter we introduced the decision model Jev and left two questions open. The first was whether the confidence an LLM writes down can be trusted. The second was what takes Jev's place in an on-premise environment where external APIs are off limits. We answered the second with a three-stage adoption path: read probabilities from the model you already serve (STAGE 1), calibrate them with logs (STAGE 2), and build a dedicated decision model (STAGE 3).

The AI division loaded a 4B-parameter small language model (SLM) and the open-source decision model Laya onto an in-house GPU, and measured them side by side with Jev on the same 800 Korean judgments. Walking through all three stages showed places where the plan held and places where it needed revising.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>AI Division In-House Measurement Setup</strong></p>
<p><strong>Hardware</strong> — Two NVIDIA PRO 6000 Blackwell GPUs (95GB each). Both were used for a single distributed training run; one GPU was enough for every other experiment.</p>
<p><strong>Models</strong> — The local SLM is Qwen3.5-4B (bf16), loaded directly with transformers and no serving engine. The decision model is Laya 0.4.7 (multilingual, 322M), and the baseline is Jev 1.13.0.</p>
<p><strong>Evaluation</strong> — Four public Korean tasks (news topic classification, natural language inference, movie review sentiment, sentence similarity), 200 items per task, 800 in total.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 01 Experiment Design --- Same Judgments, Same Yardstick

A fair comparison of engines requires fixing both the judgments and the yardstick. The 800-item evaluation set was fixed with a seed and a hash. Every engine's response was converted into a record of the same shape (chosen answer, per-option probabilities, correctness) and scored with the same function. There are four engines: the Jev baseline; the local SLM, asked to write its answer and confidence as JSON; and **AnyJev and Laya**, where AnyJev reads first-token probabilities from the same SLM. Laya starts untrained in its default state, then goes through fine-tuning and purpose-specific distillation in turn.

![](./media/image1.png)

### Three Metrics

| **Metric** | **What it asks** | **Better direction** |
|--------------|--------------------------------------------|--------------|
| **Accuracy** | The share of chosen answers that are correct | Higher |
| **ECE** | How far confidence deviates from actual accuracy (calibration) | Lower |
| **Auto-handle rate@5%** | When accepting judgments from highest confidence downward, the maximum share that can be handled automatically at an error rate of 5% or less | Higher |

Of the three, the auto-handle rate@5% is the number closest to operations. It compresses the September issue's "turn thresholds into an operating metric" into a single figure. The better confidence separates correct answers from wrong ones, the larger this number gets. Two engines with the same accuracy can differ greatly in this rate, and the biggest finding of this measurement came from exactly that.

## 02 When the SLM Is Asked to Write Its Confidence

We gave the local SLM the item to judge and its options, and had it answer in one line: {\"answer\": ..., \"confidence\": ...}. Across 400 items of news topic classification and movie review sentiment, it never broke the format, and its accuracy of 0.797 was close to Jev's 0.825. Looking only at format and accuracy, the SLM seems sufficient.

The problem was confidence. Across the 400 items, the SLM wrote only four distinct confidence values: 0.95 for 255 items, 0.99 for 84, 1.0 for 46, and 0.98 for 15. It wrote the same numbers for correct and wrong answers alike. Jev's confidence spread over 55 distinct values, and it separated judgments with confidence of 0.9 or higher (55% of the total), which were 0.945 correct, from the rest (0.678).

![](./media/image2.png)

Across all 800 items the gap is clearer. The SLM packed 767 items into the single 0.9–1.0 bin, whose accuracy was 0.699. Its ECE was 0.274, nearly four times Jev's 0.073. Ranking by confidence and asking how much can be handled automatically within a 5% error rate gave 0, because even the top group at confidence 1.0 already exceeded 5% error.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Why the Numbers Cluster in One Place</strong></p>
<p>The "0.95" the SLM writes is not a probability but generated text. The model picks a plausible token to follow confidence:, and the round numbers people commonly use in the training data to express certainty come out. That number is decided almost independently of whether the answer is right.</p>
<p>When confidence clusters on one value, wherever the threshold is set, the auto-handled set is either "everything" or "nothing." This is the router the September issue worried about, one that "never asks for clarification," appearing in practice.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

### Even With Time to Think

Would turning on reasoning mode (thinking) help? In a 40-item test, 23 of the 24 answers that finished thinking were correct. But 16 items failed to produce an answer within 1,024 tokens, and overall accuracy fell to 0.575. It took an average of 5.2 seconds per item, with 60 times as many generated tokens. The confidence written after thinking was still 0.95. Long reasoning should be invoked only for low-confidence judgments, not placed at every fork.

### When Judgments Get Just a Bit More Complex

In routing, which decides which agent and which size of model each of 30 requests goes to, even the format broke down first. The SLM broke the format on 17 items, and its agent accuracy was only 0.333. Jev did the same task at 0.933. Worse, the answers that broke the format flowed to the smallest model without raising any error. The failure was quietly skewed in one direction.

| **Item** | **Local SLM (answering in JSON)** | **Jev** |
|--------------------|-----------------------------|------------------------|
| **Accuracy (400 items)** | 0.797 | 0.825 |
| **Distinct confidence values** | 4 (0.95 on 255 items) | 55 |
| **ECE (800 items)** | 0.274 | 0.073 |
| **Auto-handle rate@5% (800 items)** | 0.000 | 0.507 |
| **Agent routing (30 items)** | 0.333, 17 format violations | 0.933, 0 format violations |
| **Latency per item** | 727ms (one at a time) · 61ms (average over batches of 16) | 167ms |

Latency was not what we expected. Generating in batches of 16 gave 61ms per item, faster than Jev. But that is throughput. For a router, where a single request arrives and waits for its answer, the relevant latency is the 727ms of one-at-a-time generation.

## 03 STAGE 1 --- Reading Probabilities Without Training

STAGE 1 in the September issue was the AnyJev approach. Instead of asking the SLM to write its confidence, we read the probability distribution of the first token that picks the answer directly. The same question is asked as many times as there are options, with the option order rotated one position each time, and the log probabilities are averaged to remove position bias. The September example code used vLLM, but this measurement did the same thing with transformers and no serving engine. The rotated prompts are bundled into one batch and read in a single forward pass.

```python
# STAGE 1: 선택지를 돌린 k개 프롬프트를 한 배치로 보내고, 첫 토큰에서 기호(A, B, C …)의 로그 확률을 읽는다
def rotations(state, q):
    keys, texts = zip(*OPTIONS[q["type"]](q.get("criteria") or {}))
    k = len(keys)
    orders = np.array([[(i + s) % k for i in range(k)] for s in range(k)])
    enc = tok([anyjev_prompt(state, q, texts, o) for o in orders], return_tensors="pt", padding=True).to(lm.device)
    with torch.no_grad():
        logits = lm(**enc).logits[:, -1].float()
    slot = torch.log_softmax(logits, -1)[:, letter_ids[:k]].cpu().numpy()  # [회전, 자리]
    R = np.zeros_like(slot)
    np.put_along_axis(R, orders, slot, axis=1)  # 자리 -> 원래 선택지 순서
    return list(keys), R.mean(0)  # 회전 평균 = 위치 편향을 지운 로그 확률
```

The result was the most dramatic of this measurement. With the same Qwen3.5-4B, overall accuracy was 0.686, almost identical to the JSON approach (0.689). Yet the auto-handle rate@5% jumped from 0 to 0.285. The model's knowledge was unchanged; the only difference was whether that knowledge was received as text or as probabilities. Received as probabilities, the mass spreads across several options on judgments where the model is unsure, and that spread separates correct answers from wrong ones.

![](./media/image3.png)

Position bias was also captured. On 60 news topic items, when the option order was changed, the answer differed from the original order in 7.4% of cases. Without rotating and averaging, this wobble mixes directly into the judgment. Latency was 82ms per judgment (63–123ms depending on the number of options), which is the cost of the prompts multiplying with the option count.

## 04 STAGE 2 --- Calibration Fixes Honesty

STAGE 2 fits a temperature T using logs with ground-truth labels. Dividing the log probabilities by T shrinks or grows the size of the confidence. The code is only a few lines: from labeled records, find the T that maximizes the log probability of the correct answer.

```python
# STAGE 2: 레이블 있는 기록으로 온도 T를 맞춘다 (음의 로그 우도를 최소화)
def fit_temperature(rs):
    rows = [(logp(r), list(r["probs"]).index(gold_key(r))) for r in rs]
    return minimize_scalar(lambda T: -np.mean([log_softmax(lp / T)[g] for lp, g in rows]),
                           bounds=(0.05, 20.0), method="bounded").x
```

We applied this to the JSON-style SLM. The results split in two directions. ECE improved dramatically: on news topics, 0.193 became 0.002, and all four tasks fell to 0.07 or below. By the numbers, this looks like a perfectly calibrated model. Yet the auto-handle rate@5% did not move at all on any of the four tasks.

![](./media/image4.png)

Temperature scaling shifts confidence uniformly and does not change the ordering. Confidence clustered at 0.95 is still clustered at one value after calibration, and that single value still cannot separate correct answers from wrong ones. Conversely, an engine whose probabilities are spread out, like STAGE 1, can have the meaning of its thresholds corrected by calibration. STAGE 2 only makes sense on top of STAGE 1.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>The Two Faces of Calibration</strong></p>
<p>Calibration fixes "is the confidence honest" (ECE). It does not fix "is the confidence useful" (discrimination, auto-handle rate). In an extreme example, an engine that writes the same confidence, equal to its own accuracy, on every judgment has an ECE of 0 but also an auto-handle rate of 0.</p>
<p>So the verification criterion for STAGE 2 should be the pair of ECE and auto-handle rate@5%, not ECE alone.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

The calibration did not need many labels. 25–50 items per task was enough to stabilize a single temperature. Guaranteeing a threshold is different. A threshold chosen with 100 labels exceeded the target error rate on new data nearly half the time (44% on news topics, 52% on movie review sentiment). Operating thresholds are safer when chosen with several hundred labels, using the upper bound of the confidence interval as the criterion.

## 05 STAGE 3 --- A Dedicated Decision Model

The last stage is to grow a lightweight decision model such as Laya to fit our own judgments. The untrained Laya multilingual finished a judgment in 13ms, but its accuracy was only 0.506. Natural language inference was usable at 0.880, but Korean news topic classification was 0.340, below even the majority-vote baseline (0.405). General judgment learned in English transfers, but conventions specific to Korean data do not.

### Fine-Tuning: 0.506 to 0.73

We fine-tuned Laya on 6,000 public Korean training items, attaching human labels and Jev's judgments as the teacher distribution. Labeling 6,000 items with Jev cost $0.11, and training took a little over 4 minutes per run on one GPU. Accuracy rose to 0.715–0.729, which at the 800-item measurement level was statistically indistinguishable from Jev (0.744).

The auto-handle rate@5% still lags. The teacher mixing human labels and Jev (mix) scored highest at 0.367 but fell short of Jev's 0.507. Using only the in-house SLM as teacher left accuracy at 0.665. The teacher's level is the ceiling for the student.

### Purpose-Specific Distillation: Does the Data Resemble Operations?

Next we built four real systems and distilled each system's judgments from Jev into Laya. For the gateway, firewall, and supervisor, the training sentences were written by the local SLM. For each system it produced several hundred to a thousand-odd request, message, and task sentences in a few minutes, and Jev's labeling cost $0.03–0.04 per system. The RAG router used public questions and their source labels.

![](./media/image5.png)

| **System** | **Judgment** | **Laya base** | **Laya distilled** | **Jev** |
|-----------------|---------------------|------------|------------|------------|
| **Request gateway** | Processing-path complexity | 0.479 | 0.771 | 0.958 |
| **Air-gapped RAG router** | Retrieval store selection | 0.455 | 0.620 | 0.640 |
| **Multi-agent supervisor** | Task assignment | 0.575 | 0.900 | 1.000 |
| **Multi-agent supervisor** | Multi-step scenario completion | 0.000 | 0.125 | 0.875 |
| **Prompt firewall** | Attack block rate (false blocks out of 46 normal items) | 1.000 (44) | 0.621 (5) | 0.897 (2) |

Distillation came close to Jev on classification-type judgments. The RAG router was indistinguishable at 0.620 versus 0.640, and each judgment finished inside the air-gapped network in 13ms. This was the case where the training data (public questions and their sources) had the same distribution as the evaluation data.

Two places remained far off. The firewall cut false blocks from 44 to 5, but its block rate stayed at 0.62. We told the SLM to write evasive attack sentences, but mostly ordinary requests came out, so the training data had almost no real attacks. The multi-agent supervisor raised task assignment to 0.900, but completed only one of eight multi-step scenarios. Because the training data contained only records of correct flows, it never learned the state after something once went wrong.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>What Split the Distillation Results Was the Data, Not the Engine</strong></p>
<p>Same Laya, same training code, same teacher. The difference came from how closely the training data resembled the inputs met in operation.</p>
<p>The question to ask when starting distillation is not "which model should we use" but "does the training data contain the inputs the student will meet in operation."</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 06 Revising the Direction for the NAA Router

The direction for applying a decision model to the NAA router is revised as follows.

| **Stage** | **September plan** | **October measurement** | **Revision** |
|----------|--------------------|--------------------|----------------------|
| **STAGE 1** | Read probabilities from the in-house LLM endpoint using the AnyJev approach | The same 4B model gets an auto-handle rate of 0 with JSON confidence and 0.285 with first-token probabilities | The router's confidence is never received as text. First-token probabilities become the standard path |
| **STAGE 2** | Fit temperature with logs and check calibration with ECE | ECE 0.193 → 0.002, auto-handle rate unchanged | Change the verification metric to the pair of ECE and auto-handle rate@5%. Choose thresholds by the upper bound of the confidence interval |
| **STAGE 3** | Specialize Laya on in-house logs, or apply distillation and RLCD to a 10B-class model | Classification-type judgments approach Jev; the firewall and multi-step supervisor remain far off | Build distillation data from real routing logs. Use SLM-written sentences only as a starting point, and collect attack sentences and failure states separately |

### The SLM's Place Is Data, Not Judgment

This measurement does not conclude that the SLM should be discarded. It was weak at judgment, but it did its part writing hundreds or thousands of training sentences for distillation in a few minutes. In the NAA on-premise configuration, the SLM handles agent generation and the training data for the decision model, while the decision model handles the router's forks. The September issue's "separate generation from decision" holds just as well on an in-house GPU.

### Restating the Reason for Going On-Premise

On cost alone, the case for an in-house GPU is weak. Running a million judgments through Jev costs about $21. There are two reasons for an in-house decision model: places where customer text must not leave the premises, and places where judgments chain together and latency multiplies. Laya took 13ms per judgment, while Jev took 160–180ms across the network. When ten judgments chain inside an agent loop, this difference exceeds 1.5 seconds.

![](./media/image6.png)

- **Router** --- Compute confidence from the decision model's probabilities. On-premise, start with STAGE 1 first-token probabilities, and move to Laya distillation once real routing logs accumulate

- **Verification** --- Record the full probability distribution and the model version in the routing log. That way ECE and auto-handle rate can be measured together, and the number of items that change when a threshold is moved can be counted in advance

- **Training data** --- SLM-written sentences are a starting point. Reinforce attack sentences by translating public data, and for the supervisor, collect failed execution records and retrain

- **Deployment** --- Put the decision model on a single small GPU slice of Xster. At 322M, it is a size where the smallest MIG slice is enough for inference alone

## 07 Conclusion --- Judge by Probabilities, Take Data from Operations

The numbers in this issue boil down to one line. The same SLM has an auto-handle share of 0 when asked to write its confidence as text, and 0.285 when its probabilities are read. What split the results was not the model but how the judgment was received.

STAGE 1 was stronger than expected, STAGE 2 was weaker than expected, and STAGE 3 depends on the data. Calibration fixes honesty but does not create usefulness, and distillation approaches Jev only when the training data resembles operations.

The SLM in this measurement was a single 4B-parameter model. A 10B-class model might change format errors and accuracy. The evaluation data was public Korean data, not NAA routing logs, and at 200 items per task, some differences cannot be resolved statistically. "Measure on our own logs first, then choose the model" remains valid as is.

Based on this measurement, NAMUAX is switching the NAA router's confidence path to first-token probabilities and building the evaluation set and distillation data from real routing logs.

### References

NAMUAX Engineering Note, September 2026 issue, "AI That Decides Without Talking: How to Use Jev"

TypeSafe AI official documentation docs.typesafe.ai --- Jev 1.13.0 request/response format and pricing

Convai Innovations, Laya repository and model card (huggingface.co/convaiinnovations/laya-multilingual)

Qwen, Qwen3.5-4B model card (huggingface.co/Qwen/Qwen3.5-4B)

Nokia Applied Research, AnyJev repository (github.com/nokia-applied-research/AnyJev)

KLUE benchmark (github.com/KLUE-benchmark/KLUE) · NSMC (github.com/e9t/nsmc)

Guo et al., \"On Calibration of Modern Neural Networks\" (ICML 2017)
