---
title: Laya, Applying a Decision Model to AnyJev On-Premises
description: Measuring a three-stage adoption path for Laya with an on-premises SLM
date: 2026-12-07
categories: [decision-model, slm, on-premise]
---

The earlier post introducing the decision model Jev left two questions open. One was whether we can trust the confidence an LLM writes down. The other was what can take Jev's place in an on-premises environment where external APIs are off limits. We answered the second question with a three-stage adoption path: read probabilities from the model already being served (STAGE 1), calibrate them with logs (STAGE 2), and build a dedicated decision model (STAGE 3).

The AI division loaded a small language model (SLM) of about 4 billion parameters and the open-source decision model Laya onto in-house GPUs, then measured them against Jev on the same 800 Korean judgments. Walking through all three stages showed that some parts went as planned and others forced us to revise the plan.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>AI Division In-House Measurement Environment</strong></p>
<p><strong>Hardware</strong> — Two NVIDIA PRO 6000 Blackwell GPUs (95GB each). Both were used only for a single distributed training run; one GPU was enough for every other experiment.</p>
<p><strong>Models</strong> — The local SLM is Qwen3.5-4B (bf16), loaded directly with transformers and no serving engine. The decision model is Laya 0.4.7 (multilingual, 322M), and the baseline is Jev 1.13.0.</p>
<p><strong>Evaluation</strong> — Four tasks from public Korean datasets (news topic classification, natural language inference, movie review sentiment, sentence similarity), 200 samples per task, 800 in total.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 01 Experiment Design --- Same Judgments, Same Yardstick

Comparing engines fairly requires fixing both the judgments and the yardstick. We fixed the 800-sample evaluation set with seeds and hashes, converted every engine's response into the same record format (chosen answer, per-option probabilities, correctness), and scored them all with the same function. There are four engines: the baseline Jev; a local SLM prompted to write its answer and confidence as JSON; and **AnyJev and Laya**, where AnyJev reads first-token probabilities from that same SLM. Laya starts from its untrained default state and then goes through fine-tuning and purpose-specific distillation, in that order.

![](./media/image1.png)

### Three Metrics

| **Metric** | **What it asks** | **Better direction** |
|--------------|--------------------------------------------|--------------|
| **Accuracy** | The fraction of chosen answers that are correct | Higher |
| **ECE** | How far confidence deviates from actual accuracy (calibration) | Lower |
| **Throughput@5%** | The largest fraction that can be auto-processed at an error rate of 5% or below, accepting judgments from highest confidence downward | Higher |

Of the three, the number closest to operations is Throughput@5%. It compresses the earlier post's "turn the threshold into an operational metric" into a single number. The better confidence separates correct answers from wrong ones, the larger this number becomes. Two engines with the same accuracy can differ greatly in throughput, and the biggest finding of this measurement came from exactly that.

## 02 When You Ask the SLM to Write Its Confidence

We gave the local SLM a judgment target and its options, and had it answer in a single line of {"answer": ..., "confidence": ...}. On the 400 samples of news topic classification and movie review sentiment, it never broke the format, and its accuracy of 0.797 was close to Jev's 0.825. Looking only at format and accuracy, the SLM seems sufficient.

The problem was the confidence. Across the 400 samples, the SLM wrote only four distinct confidence values: 0.95 for 255 samples, 0.99 for 84, 1.0 for 46, and 0.98 for 15. It wrote the same numbers for correct and wrong answers alike. Jev's confidence spread across 55 distinct values, and it separated judgments with confidence of 0.9 or higher (55% of the total), which it got right at 0.945, from the rest (0.678).

![](./media/image2.png)

Widening to all 800 samples makes the gap clearer. The SLM packed 767 samples into the single 0.9–1.0 range, where the accuracy was 0.699. Its ECE was 0.274, nearly four times Jev's 0.073. Sorting by confidence and counting what can be auto-processed within 5% error gave 0, because the error rate already exceeded 5% in the first group, confidence 1.0, at the very front of the line.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Why the numbers cluster in one place</strong></p>
<p>The "0.95" the SLM writes is not a probability but generated text. The model picks a plausible token to follow confidence:, and the round numbers people commonly use when stating confidence in the training data come out. That number is determined almost independently of whether the answer is correct.</p>
<p>When confidence clusters on one value, wherever you put the threshold, the auto-processed set is either "everything" or "nothing." This is the router the earlier post worried about, one that "never asks for clarification," showing up in practice.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

### Even With Time to Think

Would turning on reasoning mode (thinking) help? In a 40-sample test, 23 of the 24 answers that finished thinking were correct. But 16 samples failed to produce an answer within 1,024 tokens, and overall accuracy actually fell to 0.575. Each sample took 5.2 seconds on average, with 60 times as many generated tokens. The confidence written after thinking was still 0.95. Long reasoning should be called only for low-confidence judgments, not placed at every fork.

### When Judgments Get Slightly More Complex

In routing, where 30 requests had to be sent to a particular agent and a particular model size, the format broke down first. The SLM violated the format in 17 cases, and agent accuracy reached only 0.333. Jev did the same job at 0.933. Worse, the answers that broke the format flowed to the smallest model without raising any error. The failures were silently skewed in one direction.

| **Item** | **Local SLM (answering in JSON)** | **Jev** |
|--------------------|-----------------------------|------------------------|
| **Accuracy (400 samples)** | 0.797 | 0.825 |
| **Distinct confidence values** | 4 (0.95 in 255 samples) | 55 |
| **ECE (800 samples)** | 0.274 | 0.073 |
| **Throughput@5% (800 samples)** | 0.000 | 0.507 |
| **Agent routing (30 samples)** | 0.333, 17 format violations | 0.933, 0 format violations |
| **Latency per sample** | 727ms (one at a time) · 61ms (average with batches of 16) | 167ms |

Latency was not what we expected. Generating in batches of 16 gave 61ms per sample, faster than Jev. But that is throughput. For a router, where a single request arrives and waits for its answer, the relevant latency is the 727ms from generating one at a time.

## 03 STAGE 1 --- Reading Probabilities Without Training

STAGE 1 in the earlier post was the AnyJev approach. Instead of asking the SLM to write its confidence, we read directly the probability distribution over the first token that selects the answer. We ask the same question as many times as there are options, rotating the option order one slot each time, and average the log probabilities to cancel position bias. The earlier post's example code used vLLM, but this measurement did the same thing with transformers and no serving engine. The prompts are bundled into one batch and read in a single forward pass.

```python
# STAGE 1: send the k option-rotated prompts as one batch and read the log probability of the symbols (A, B, C …) at the first token
def rotations(state, q):
    keys, texts = zip(*OPTIONS[q["type"]](q.get("criteria") or {}))
    k = len(keys)
    orders = np.array([[(i + s) % k for i in range(k)] for s in range(k)])
    enc = tok([anyjev_prompt(state, q, texts, o) for o in orders], return_tensors="pt", padding=True).to(lm.device)
    with torch.no_grad():
        logits = lm(**enc).logits[:, -1].float()
    slot = torch.log_softmax(logits, -1)[:, letter_ids[:k]].cpu().numpy()  # [rotation, slot]
    R = np.zeros_like(slot)
    np.put_along_axis(R, orders, slot, axis=1)  # slot -> original option order
    return list(keys), R.mean(0)  # rotation average = log probabilities with position bias removed
```

The result was the most dramatic of this measurement. With the same Qwen3.5-4B, overall accuracy was 0.686, almost identical to the JSON approach (0.689). Yet Throughput@5% jumped from 0 to 0.285. The model's knowledge stayed the same; all that changed was whether we received that knowledge as text or as probabilities. Received as probabilities, the mass spreads across several options on judgments where the model is confused, and that spread separates correct answers from wrong ones.

![](./media/image3.png)

Position bias was also captured. On 60 news topic samples, the fraction whose answer differed from the original order after the option order was changed was 7.4%. Without rotating and averaging, this wobble mixes straight into the judgment. Latency was 82ms per judgment (63–123ms depending on the number of options), which is the cost of prompts multiplying by the number of options.

## 04 STAGE 2 --- Calibration Fixes Honesty

STAGE 2 fits a temperature T using logs with ground-truth labels. Dividing the log probabilities by T shrinks or enlarges the magnitude of confidence. The code takes only a few lines: from labeled records, find the T that maximizes the log probability of the correct answer.

```python
# STAGE 2: fit the temperature T with labeled records (minimize negative log-likelihood)
def fit_temperature(rs):
    rows = [(logp(r), list(r["probs"]).index(gold_key(r))) for r in rs]
    return minimize_scalar(lambda T: -np.mean([log_softmax(lp / T)[g] for lp, g in rows]),
                           bounds=(0.05, 20.0), method="bounded").x
```

We applied this to the JSON-style SLM. The result split in two directions. ECE improved dramatically: on news topics, 0.193 became 0.002, and all four tasks dropped to 0.07 or below. By the numbers alone, it is a perfectly calibrated model. But Throughput@5% did not move at all in any of the four tasks.

![](./media/image4.png)

Temperature scaling only shifts confidence uniformly and does not change the ordering. Confidence clustered at 0.95 stays clustered at a single value after calibration, and a single value still cannot separate correct answers from wrong ones. Conversely, for an engine whose probabilities are spread out, as in STAGE 1, calibration can correct what the threshold means. STAGE 2 is meaningful only on top of STAGE 1.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Two faces of calibration</strong></p>
<p>Calibration fixes "is the confidence honest" (ECE). It cannot fix "is the confidence useful" (discrimination, throughput). In an extreme example, an engine that writes the same confidence, equal to its own accuracy, on every judgment has an ECE of 0 but also a throughput of 0.</p>
<p>So the validation criterion for STAGE 2 should be the pair of ECE and Throughput@5%, not ECE alone.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

Calibration did not need many labels. For each task, 25–50 samples were enough to stabilize the temperature. Guaranteeing a threshold is a different matter. A threshold chosen with 100 labels exceeded the target error rate on new data nearly half the time (44% on news topics, 52% on movie review sentiment). It is safer to choose the operating threshold with several hundred labels, using the upper bound of the confidence interval.

## 05 STAGE 3 --- A Dedicated Decision Model

The last stage is to grow a lightweight decision model such as Laya to fit our judgments. Untrained Laya multilingual finished a judgment in 13ms but reached only 0.506 accuracy. Natural language inference was a usable 0.880, but Korean news topic classification was 0.340, lower even than the majority-vote baseline (0.405). General judgment learned in English transfers, but conventions specific to Korean data do not.

### Fine-tuning: From 0.506 to 0.73

We fine-tuned Laya on 6,000 public Korean training samples, attaching human votes and Jev's judgments as the teacher distribution. Labeling 6,000 samples with Jev cost $0.11, and each training run took a little over 4 minutes on a single GPU. Accuracy rose to 0.715–0.729, which at the 800-sample level was statistically indistinguishable from Jev (0.744).

Throughput@5% still has a gap. The teacher mixing human votes and Jev (mix) was highest at 0.367 but fell short of Jev's 0.507. Using only the in-house SLM as the teacher left accuracy at 0.665. The teacher's level becomes the student's ceiling.

### Purpose-Specific Distillation: Does the Data Resemble Operations?

Next we built four real systems and distilled each system's judgments from Jev to Laya. For the gateway, firewall, and supervisor, the local SLM wrote the training sentences. It produced hundreds to a thousand-plus request, message, and task sentences per system in a few minutes, and Jev's labeling cost was $0.03–0.04 per system. For the RAG router, we used public questions and their source labels.

![](./media/image5.png)

| **System** | **Judgment** | **Laya default** | **Laya distilled** | **Jev** |
|-----------------|---------------------|------------|------------|------------|
| **Request gateway** | Processing path complexity | 0.479 | 0.771 | 0.958 |
| **Air-gapped RAG router** | Retrieval store selection | 0.455 | 0.620 | 0.640 |
| **Multi-agent supervisor** | Task assignment | 0.575 | 0.900 | 1.000 |
| **Multi-agent supervisor** | Multi-step scenario completion | 0.000 | 0.125 | 0.875 |
| **Prompt firewall** | Attack block rate (false blocks out of 46 normal) | 1.000 (44) | 0.621 (5) | 0.897 (2) |

Distillation came close to Jev on classification-type judgments. The RAG router was indistinguishable at 0.620 versus 0.640, and each judgment finished in 13ms inside the air-gapped network. This was the case where the training data (public questions and their sources) had the same distribution as the evaluation data.

Two places still had a large gap. The firewall cut false blocks from 44 to 5, but its block rate stayed at 0.62. We told the SLM to write bypass attack sentences, but mostly ordinary requests came out, so the training data had almost no real attacks. The multi-agent supervisor raised task assignment to 0.900, but completed only one of eight multi-step scenarios. Because the training data contained only records of correct runs, it could not learn the state after something had gone wrong.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>What separated the distillation results was the data, not the engine</strong></p>
<p>It was the same Laya, the same training code, and the same teacher. The difference came from how closely the training data resembled the inputs met in operation.</p>
<p>The question to ask when starting distillation is not "which model should we use" but "does the training data contain the inputs the student will meet in operation."</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 06 Revising the Direction for Applying This to the NAA Router

We revise the direction for applying the decision model to the NAA router as follows.

| **Stage** | **Original plan** | **Measured result** | **Revision** |
|----------|--------------------|--------------------|----------------------|
| **STAGE 1** | Read probabilities with the AnyJev approach from the in-house LLM endpoint | The same 4B model had throughput 0 with JSON confidence and 0.285 with first-token probabilities | Never receive the router's confidence as text. Make first-token probabilities the standard path |
| **STAGE 2** | Fit the temperature from logs and check calibration with ECE | ECE 0.193 → 0.002, throughput unchanged | Change the validation metric to the ECE and Throughput@5% pair. Choose thresholds by the confidence-interval upper bound |
| **STAGE 3** | Specialize Laya with in-house logs, or apply distillation and RLCD to a 10B-class model | Classification judgments approach Jev; the firewall and multi-step supervisor have a large gap | Build distillation data from real routing logs. Use SLM-written sentences only as a starting point, and collect attack sentences and failure states separately |

### The SLM's Place Is Data, Not Judgment

This measurement does not conclude that we should discard the SLM. It was weak at judgment, but it did its part in writing hundreds or thousands of training sentences for distillation within minutes. In the NAA on-premises setup, the SLM handles agent generation and the decision model's training data, while the decision model handles the router's forks. The earlier post's "separate generation from decision" holds just as well on in-house GPUs.

### Restating Why We Go On-Premises

On cost alone, the case for in-house GPUs is weak. Producing a million judgments with Jev costs around $21. There are two reasons an in-house decision model is needed: places where customer sentences must not leave the premises, and places where judgments chain together and the latency multiplies. Laya took 13ms per judgment, while Jev took 160–180ms across the network. If ten judgments chain in an agent loop, this difference exceeds 1.5 seconds.

![](./media/image6.png)

- **Router** --- Compute confidence from the decision model's probabilities. On-premises, start with STAGE 1's first-token probabilities and move to Laya distillation once real routing logs accumulate.

- **Validation** --- Record the full probability distribution and the model version in the routing logs. That lets us measure ECE and throughput together, and count in advance how many judgments change when the threshold is moved.

- **Training data** --- SLM-written sentences are a starting point. Reinforce attack sentences by translating public data, and have the supervisor relearn from collected records of failed runs.

- **Deployment** --- Put the decision model on one small GPU slice of Xster. At 322M parameters, the smallest MIG slice is enough for inference alone.

## 07 Conclusion --- Judgment as Probabilities, Data from Operations

Compressing this post's numbers into one line: even the same SLM has an auto-processable share of 0 when it writes its confidence as text, and 0.285 when we read it as probabilities. What separated the results was not the model but the way we receive the judgment.

STAGE 1 was stronger than expected, STAGE 2 was weaker than expected, and STAGE 3 depends on the data. Calibration only fixes honesty and does not create usefulness, and distillation approaches Jev only when the training data resembles operations.

The SLM in this measurement was a single 4-billion-parameter model. A 10B-class model could change the format errors and accuracy. The evaluation data was public Korean data, not NAA routing logs, and with 200 samples per task some differences are statistically indistinguishable. "Measure with our own logs first, then choose the model" remains valid.

Based on this measurement, NAMUAX is switching the NAA router's confidence path to first-token probabilities and building evaluation sets and distillation data from real routing logs.

## References

* NAMUAX, "말하지 않고 결정하는 AI, Jev 활용법"

* TypeSafe AI official documentation <https://docs.typesafe.ai> --- Jev 1.13.0 request/response format and pricing

* Convai Innovations, Laya repository and model card (<https://huggingface.co/convaiinnovations/laya-multilingual>)

* Qwen, Qwen3.5-4B model card (<https://huggingface.co/Qwen/Qwen3.5-4B>)

* Nokia Applied Research, AnyJev repository (<https://github.com/nokia-applied-research/AnyJev>)

* KLUE benchmark (<https://github.com/KLUE-benchmark/KLUE>) · NSMC (<https://github.com/e9t/nsmc>)

* Guo et al., "On Calibration of Modern Neural Networks" (ICML 2017)
