---
title: Applying Decision Models On-Premises with Laya and AnyJev
description: Measuring the three-stage Laya adoption path from the September issue with an on-premises SLM
date: 2026-12-07
categories: [decision-model, slm, on-premise]
---

In the September newsletter we introduced the decision model Jev and left two questions open. The first was whether the confidence an LLM writes down can be trusted. The second was what can take over Jev's role in an on-premises environment where external APIs are off limits. We answered the second with a three-stage adoption path: read probabilities from the model you already serve (STAGE 1), calibrate them with logs (STAGE 2), and build a dedicated decision model (STAGE 3).

The AI Division loaded a roughly 4B-parameter small language model (SLM) and the open-source decision model Laya onto an in-house GPU, and measured them side by side with Jev on the same 800 Korean judgments. Walking through the three stages in practice, some parts went as planned and others forced us to revise the plan.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>AI Division in-house measurement environment</strong></p>
<p><strong>Hardware</strong> — Two NVIDIA PRO 6000 Blackwell GPUs (95GB each). Both were used for a single distributed training run only; one GPU was enough for every other experiment.</p>
<p><strong>Models</strong> — The local SLM is Qwen3.5-4B (bf16), loaded directly with transformers and no serving engine. The decision model is Laya 0.4.7 (multilingual, 322M), and the baseline is Jev 1.13.0.</p>
<p><strong>Evaluation</strong> — Four public Korean tasks (news topic classification, natural language inference, movie review sentiment, sentence similarity), 200 items per task, 800 in total.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 01 Experiment design --- same judgments, same yardstick

A fair comparison of engines requires fixing both the judgments and the yardstick. The 800-item evaluation set is fixed by seed and hash, and every engine's response is converted into the same record format (chosen answer, per-option probabilities, correctness) and scored with the same function. There are four engines: the Jev baseline; the local SLM asked to write its answer and confidence as JSON; **AnyJev and Laya**, where AnyJev reads first-token probabilities from the same SLM; and Laya itself. Laya starts from its untrained default state and then goes through fine-tuning and purpose-specific distillation in turn.

![](./media/image1.png)

### Three metrics

| **Metric** | **What it asks** | **Better direction** |
|--------------|--------------------------------------------|--------------|
| **Accuracy** | Fraction of chosen answers that are correct | Higher |
| **ECE** | How far confidence deviates from actual accuracy (calibration) | Lower |
| **Auto-handle rate@5%** | When accepting the most confident judgments first, the largest fraction that can be handled automatically at an error rate of 5% or less | Higher |

Of the three, the auto-handle rate@5% is the number closest to operations. It compresses the September idea of "turning thresholds into an operating metric" into a single number. The better confidence separates correct answers from wrong ones, the larger this number gets. Two engines with the same accuracy can differ sharply in this rate, and the biggest finding of this measurement came from exactly that.

## 02 When you ask an SLM to write its confidence

We gave the local SLM a judgment target and its options and had it answer in a single line, {\"answer\": ..., \"confidence\": ...}. On 400 items of news topic classification and movie review sentiment, it never broke the format, and its accuracy of 0.797 was close to Jev's 0.825. Looking only at format and accuracy, the SLM seems sufficient.

The problem was the confidence. Across the 400 items, the SLM wrote only four distinct values: 0.95 on 255 items, 0.99 on 84, 1.0 on 46, and 0.98 on 15. It wrote the same numbers for correct and wrong answers alike. Jev's confidence spread across 55 distinct values, and it separated judgments with confidence of 0.9 or higher (55% of the total), which it got right at 0.945, from the rest (0.678).

![](./media/image2.png)

Across all 800 items the gap is clearer. The SLM packed 767 items into the single 0.9–1.0 bin, whose accuracy was 0.699. Its ECE was 0.274, nearly four times Jev's 0.073. Ranking by confidence and asking how much can be handled automatically within a 5% error rate, the answer was zero, because the very first group, confidence 1.0, already exceeded 5% error.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Why the numbers pile up in one place</strong></p>
<p>The "0.95" an SLM writes is not a probability but generated text. The model picks a plausible token to follow confidence:, and the round numbers people commonly use when stating confidence in the training data come out. Those numbers are chosen almost independently of whether the answer is correct.</p>
<p>When confidence piles up on one value, wherever you set the threshold, the auto-handled set becomes either "everything" or "nothing." The router that "never asks back," which we worried about in the September issue, actually appeared.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

### Even with time to think

Would turning on thinking mode help? In a 40-item test, 23 of the 24 answers that finished thinking were correct. But 16 items failed to produce an answer within 1,024 tokens, and overall accuracy actually dropped to 0.575. Each item took 5.2 seconds on average, with 60 times as many generated tokens. The confidence written after thinking was still 0.95. Long reasoning should be reserved for low-confidence judgments, not placed at every fork.

### Even slightly more complex judgments

On routing, deciding which agent and which model size should receive each of 30 requests, the format broke first. The SLM violated the format on 17 items, and its agent accuracy was only 0.333. Jev did the same task at 0.933. Worse, the answers that broke format flowed to the smallest model without raising any error. The failures were silently skewed in one direction.

| **Item** | **Local SLM (answering in JSON)** | **Jev** |
|--------------------|-----------------------------|------------------------|
| **Accuracy (400 items)** | 0.797 | 0.825 |
| **Distinct confidence values** | 4 (0.95 on 255 items) | 55 |
| **ECE (800 items)** | 0.274 | 0.073 |
| **Auto-handle rate@5% (800 items)** | 0.000 | 0.507 |
| **Agent routing (30 items)** | 0.333, 17 format violations | 0.933, 0 format violations |
| **Latency per item** | 727ms (one at a time) · 61ms (average in batches of 16) | 167ms |

Latency was not what we expected. Generating in batches of 16 gave 61ms per item, faster than Jev. But that is throughput. For a router where a single request arrives and waits for its answer, the latency is the 727ms of one-at-a-time generation.

## 03 STAGE 1 --- reading probabilities with no training

STAGE 1 in the September issue was the AnyJev approach. Instead of asking the SLM to write its confidence, we read the probability distribution of the first token that selects the answer. The same question is asked as many times as there are options, rotating the option order one position each time, and the log probabilities are averaged to remove position bias. The September example code used vLLM, but this measurement did the same job with transformers and no serving engine. The rotated prompts are bundled into one batch and read in a single forward pass.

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

The result was the most dramatic of this measurement. With the same Qwen3.5-4B, overall accuracy was 0.686, nearly identical to the JSON approach (0.689). Yet the auto-handle rate@5% jumped from 0 to 0.285. The model's knowledge stayed the same; the only change was whether that knowledge was received as text or as probabilities. Received as probabilities, the mass spreads across several options on judgments where the model is unsure, and that spread separates correct answers from wrong ones.

![](./media/image3.png)

Position bias was also captured. On 60 news topic items, the fraction whose answer changed when the option order was shuffled was 7.4%. Without rotating and averaging, this wobble mixes directly into the judgment. Latency was 82ms per judgment (63–123ms depending on the number of options). This is the cost of prompts growing with the number of options.

## 04 STAGE 2 --- calibration fixes honesty

STAGE 2 fits a temperature T using logs with ground-truth labels. Dividing the log probabilities by T shrinks or inflates the size of the confidence. The code takes only a few lines: from labeled records, find the T that maximizes the log probability of the correct answer.

```python
# STAGE 2: 레이블 있는 기록으로 온도 T를 맞춘다 (음의 로그 우도를 최소화)
def fit_temperature(rs):
    rows = [(logp(r), list(r["probs"]).index(gold_key(r))) for r in rs]
    return minimize_scalar(lambda T: -np.mean([log_softmax(lp / T)[g] for lp, g in rows]),
                           bounds=(0.05, 20.0), method="bounded").x
```

We applied this to the JSON-style SLM. The result split in two directions. ECE improved dramatically: on news topics 0.193 became 0.002, and all four tasks fell to 0.07 or below. By the numbers alone, it looks like a perfectly calibrated model. Yet the auto-handle rate@5% did not move at all on any of the four tasks.

![](./media/image4.png)

Temperature scaling shifts confidence uniformly and does not change the ordering. Confidence piled up at 0.95 is still piled up at one value after calibration, and that one value still cannot separate correct answers from wrong ones. Conversely, for an engine whose probabilities are spread, as in STAGE 1, calibration can correct what a threshold means. STAGE 2 only has meaning on top of STAGE 1.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>The two faces of calibration</strong></p>
<p>Calibration fixes whether confidence is honest (ECE). It cannot fix whether confidence is useful (discrimination, handle rate). In an extreme example, an engine that writes its own overall accuracy as the confidence for every judgment has an ECE of 0 but also a handle rate of 0.</p>
<p>So the validation criterion for STAGE 2 should be the pair of ECE and auto-handle rate@5%, not ECE alone.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

Calibration did not need many labels. 25–50 items per task was enough to stabilize a single temperature. Guaranteeing a threshold is a different matter. A threshold chosen with 100 labels exceeded the target error rate on new data with nearly even odds (44% on news topics, 52% on movie review sentiment). It is safer to choose operating thresholds with several hundred labels, based on the upper bound of the confidence interval.

## 05 STAGE 3 --- a dedicated decision model

The last stage is growing a lightweight decision model such as Laya to fit our own judgments. The untrained Laya multilingual finished a judgment in 13ms but reached only 0.506 accuracy. Natural language inference was usable at 0.880, but Korean news topic classification was 0.340, lower even than the majority-vote baseline (0.405). General judgment learned in English transfers, but conventions specific to Korean data do not.

### Fine-tuning: from 0.506 to 0.73

We fine-tuned Laya on 6,000 public Korean training items, attaching human votes and Jev judgments as the teacher distribution. Labeling the 6,000 items with Jev cost $0.11, and each training run took a little over 4 minutes on a single GPU. Accuracy rose to 0.715–0.729, statistically indistinguishable from Jev (0.744) at the level measurable with 800 items.

The auto-handle rate@5% still lags. The teacher that mixed human votes and Jev (mix) was highest at 0.367 but fell short of Jev's 0.507. Using only the in-house SLM as the teacher left accuracy at 0.665. The teacher's quality is the student's ceiling.

### Purpose-specific distillation: does the data resemble operations?

Next we built four real systems and distilled each system's judgments from Jev into Laya. The training sentences for the gateway, firewall, and supervisor were written by the local SLM. For each, it produced hundreds to a thousand-plus request, message, and task sentences in minutes, and Jev's labeling cost was $0.03–0.04 each. The RAG router used public questions and their source labels.

![](./media/image5.png)

| **System** | **Judgment** | **Laya base** | **Laya distilled** | **Jev** |
|-----------------|---------------------|------------|------------|------------|
| **Request gateway** | Processing-path complexity | 0.479 | 0.771 | 0.958 |
| **Closed-network RAG router** | Search store selection | 0.455 | 0.620 | 0.640 |
| **Multi-agent supervisor** | Task assignment | 0.575 | 0.900 | 1.000 |
| **Multi-agent supervisor** | Multi-step scenario completion | 0.000 | 0.125 | 0.875 |
| **Prompt firewall** | Attack block rate (false blocks among 46 normal) | 1.000 (44 items) | 0.621 (5 items) | 0.897 (2 items) |

Distillation came close to Jev on classification-type judgments. The RAG router was indistinguishable at 0.620 versus 0.640, and each judgment finished inside the closed network in 13ms. This was the case where the training data (public questions and their sources) had the same distribution as the evaluation data.

Two places remained far off. The firewall reduced false blocks from 44 to 5 but its block rate stayed at 0.62. We told the SLM to write bypass-attack sentences, but mostly ordinary requests came out, so the training data had almost no real attacks. The multi-agent supervisor raised task assignment to 0.900, but on multi-step scenarios it completed only one of eight. The training data contained only records of correct flows, so it never learned the state after something once went wrong.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>What split distillation was the data, not the engine</strong></p>
<p>It was the same Laya, the same training code, and the same teacher. The difference came from how closely the training data resembled the inputs encountered in operations.</p>
<p>The question to ask when starting distillation is not "which model should we use" but "does the training data contain the inputs the student will meet in operations?"</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 06 Revising the direction for the NAA router

The direction for applying decision models to the NAA router is revised as follows.

| **Stage** | **September plan** | **October measurement** | **Revision** |
|----------|--------------------|--------------------|----------------------|
| **STAGE 1** | Read probabilities from the in-house LLM endpoint using the AnyJev approach | The same 4B model: handle rate 0 with JSON confidence, 0.285 with first-token probabilities | The router's confidence is never taken as text. First-token probability is the standard path |
| **STAGE 2** | Fit temperature with logs and check calibration with ECE | ECE 0.193 → 0.002, handle rate unchanged | Change the validation metric to the pair of ECE and auto-handle rate@5%. Choose thresholds by the confidence-interval upper bound |
| **STAGE 3** | Specialize Laya on in-house logs, or apply distillation and RLCD to a 10B-class model | Classification-type judgments approach Jev; firewall and multi-step supervision remain far off | Build distillation data from real routing logs. Use SLM-written sentences only as a starting point, and collect attack sentences and failure states separately |

### The SLM's place is data, not judgment

This measurement does not conclude that we should abandon SLMs. The SLM was weak at judgment, but it earned its keep by writing hundreds or thousands of distillation training sentences in minutes. In the NAA on-premises setup, the SLM handles agent generation and the decision model's training data, while the decision model handles the router's forks. The September principle of "separate generation from decision" holds on an in-house GPU as well.

### Restating why we go on-premises

On cost alone, the case for an in-house GPU is weak. Producing 1 million judgments with Jev costs around $21. There are two reasons to need an in-house decision model: places where customer sentences must not leave the premises, and places where judgments chain together and latency multiplies. Laya took 13ms per judgment, while Jev took 160–180ms across the network. If ten judgments chain inside an agent loop, this difference exceeds 1.5 seconds.

![](./media/image6.png)

- **Router** --- Compute confidence from the decision model's probabilities. On-premises, start with STAGE 1 first-token probabilities, and move to Laya distillation once real routing logs accumulate

- **Validation** --- Record the full probability distribution and model version in routing logs. That lets us measure ECE and handle rate together, and count in advance how many items change when a threshold is changed

- **Training data** --- SLM-written sentences are a starting point. Reinforce attack sentences by translating public data, and for the supervisor, collect failed execution records and retrain

- **Deployment** --- Put the decision model on one small GPU slice in Xster. At 322M parameters, the minimum MIG slice is enough for inference alone

## 07 Conclusion --- judgment as probability, data from operations

The numbers of this issue boil down to one line. The same SLM has an auto-handle share of 0 when asked to write its confidence, and 0.285 when its probabilities are read. What split the results was not the model but how the judgment was received.

STAGE 1 was stronger than expected, STAGE 2 weaker than expected, and STAGE 3 depends on the data. Calibration only fixes honesty and does not create usefulness, and distillation approaches Jev only when the training data resembles operations.

The SLM in this measurement was a single 4B-parameter model. A 10B-class model could change the format errors and accuracy. The evaluation data was public Korean data, not NAA routing logs, and at 200 items per task some differences are statistically unresolved. "Measure with our own logs first, then choose the model" remains valid as is.

Based on this measurement, NAMUAX is switching the NAA router's confidence path to first-token probabilities and building evaluation sets and distillation data from real routing logs.

## References

* NAMUAX Engineering Note, September 2026 issue, "AI That Decides Without Saying: Using Jev"

* TypeSafe AI official docs <https://docs.typesafe.ai> --- Jev 1.13.0 request/response format and pricing

* Convai Innovations, Laya repository and model card (<https://huggingface.co/convaiinnovations/laya-multilingual>)

* Qwen, Qwen3.5-4B model card (<https://huggingface.co/Qwen/Qwen3.5-4B>)

* Nokia Applied Research, AnyJev repository (<https://github.com/nokia-applied-research/AnyJev>)

* KLUE benchmark (<https://github.com/KLUE-benchmark/KLUE>) · NSMC (<https://github.com/e9t/nsmc>)

* Guo et al., "On Calibration of Modern Neural Networks" (ICML 2017)
