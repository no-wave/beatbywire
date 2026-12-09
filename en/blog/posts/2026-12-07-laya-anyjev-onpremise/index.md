---
title: Applying Decision Models On-Premises with Laya and AnyJev
description: Measuring the three-stage Laya adoption path from the September issue with an on-premises SLM
date: 2026-12-07
categories: [decision-model, slm, on-premise]
---

In the September newsletter we introduced the decision model Jev and left two questions open. The first was whether we can trust the confidence an LLM writes down. The second was what can fill Jev's role on-premises, where external APIs are off limits. We answered the second with a three-stage adoption path: read probabilities from the model already being served (STAGE 1), calibrate them with logs (STAGE 2), and build a dedicated decision model (STAGE 3).

The AI Division put a small language model (SLM) of about 4 billion parameters and the open-source decision model Laya on in-house GPUs, then measured them side by side with Jev on the same 800 Korean judgments. Walking through the three stages for real, some parts went as planned and some parts forced us to revise the plan.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>AI Division in-house measurement environment</strong></p>
<p><strong>Hardware</strong> — Two NVIDIA PRO 6000 Blackwell GPUs (95GB each). Both were used for a single distributed training run; one GPU was enough for the other experiments.</p>
<p><strong>Models</strong> — The local SLM is Qwen3.5-4B (bf16), loaded directly with transformers and no serving engine. The decision model is Laya 0.4.7 (multilingual, 322M), and the baseline is Jev 1.13.0.</p>
<p><strong>Evaluation</strong> — Four tasks on public Korean datasets (news topic classification, natural language inference, movie review sentiment, sentence similarity), 200 items per task, 800 in total.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 01 Experiment design --- same judgments, same yardstick

To compare engines fairly, the judgments and the yardstick must be fixed. We fixed the 800-item evaluation set with a seed and a hash, converted every engine's response into the same record format (chosen answer, per-option probabilities, correctness), and measured them with the same functions. There are four engines: the baseline Jev, a local SLM prompted to write its answer and confidence as JSON, **AnyJev and Laya**, and the same SLM with first-token probabilities read directly. Laya starts from its untrained default state and goes through fine-tuning and then purpose-specific distillation.

![](./media/image1.png)

### Three metrics

| **Metric** | **What it asks** | **Better direction** |
|--------------|--------------------------------------------|--------------|
| **Accuracy** | The share of chosen answers that are correct | Higher |
| **ECE** | How far confidence deviates from the actual accuracy (calibration) | Lower |
| **Throughput@5%** | The largest share that can be handled automatically at an error rate of 5% or less, accepting judgments from the most confident down | Higher |

Of the three, throughput@5% is closest to operations. It compresses the September issue's "turn the threshold into an operating metric" into a single number. The better confidence separates right answers from wrong ones, the larger this number gets. Throughput can differ greatly even at equal accuracy, and the biggest finding of this measurement came from exactly that.

## 02 When you ask an SLM to write its confidence

We gave the local SLM a judgment item and its options, and had it answer in one line: {\"answer\": ..., \"confidence\": ...}. On the 400 items of news topic classification and movie review sentiment, it never broke the format, and its accuracy of 0.797 was close to Jev's 0.825. Judging by format and accuracy alone, the SLM looks sufficient.

The problem was confidence. Across the 400 items, the SLM wrote only four distinct confidence values: 0.95 on 255 items, 0.99 on 84, 1.0 on 46, and 0.98 on 15. It wrote the same numbers for right and wrong answers alike. Jev's confidence spread over 55 distinct values, and it separated the judgments with confidence of 0.9 or higher (55% of the total), which it got right at 0.945, from the rest (0.678).

![](./media/image2.png)

Over all 800 items the difference is clearer. The SLM packed 767 items into the single 0.9–1.0 bin, and the accuracy in that bin was 0.699. Its ECE was 0.274, almost four times Jev's 0.073. Ranking by confidence and counting how much could be handled automatically within a 5% error rate gave 0, because even the top group at confidence 1.0 already exceeded 5% error.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Why the numbers cluster in one place</strong></p>
<p>The "0.95" the SLM writes is not a probability but generated text. The model picks a plausible token to follow confidence:, and the round numbers people commonly use when writing confidence in the training data come out. That number is decided almost independently of whether the answer is correct.</p>
<p>When confidence clusters on one value, wherever you set the threshold, the items handled automatically are either "all" or "none." The router from the September issue that "never asks back" is exactly what appeared.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

### Even with time to think

Would turning on reasoning mode (thinking) help? In a 40-item test, 23 of the 24 answers that finished thinking were correct. But 16 items failed to produce an answer within 1,024 tokens, and overall accuracy actually fell to 0.575. It took 5.2 seconds per item on average, with 60 times as many generated tokens. The confidence written after thinking was still 0.95. Long reasoning should be called only for low-confidence judgments, not placed at every fork.

### Even slightly more complex judgments

In routing, which decides which agent and which model size each of 30 requests goes to, the format broke down first. The SLM broke the format on 17 items, and agent accuracy reached only 0.333. Jev did the same job at 0.933. Worse, the answers that broke the format flowed to the smallest model without raising any error. The failure was silently skewed in one direction.

| **Item** | **Local SLM (answering in JSON)** | **Jev** |
|--------------------|-----------------------------|------------------------|
| **Accuracy (400 items)** | 0.797 | 0.825 |
| **Distinct confidence values** | 4 (0.95 on 255 items) | 55 |
| **ECE (800 items)** | 0.274 | 0.073 |
| **Throughput@5% (800 items)** | 0.000 | 0.507 |
| **Agent routing (30 items)** | 0.333, 17 format violations | 0.933, 0 format violations |
| **Latency per item** | 727ms (one at a time) · 61ms (average over batches of 16) | 167ms |

Latency was not what we expected. Generating in batches of 16 gave 61ms per item, faster than Jev. But that is throughput. For a router, where one request arrives and waits for an answer, latency is the 727ms from one-at-a-time generation.

## 03 STAGE 1 --- reading probabilities without training

STAGE 1 in the September issue was the AnyJev approach. Instead of asking the SLM to write its confidence, we read directly the probability distribution of the first token that selects the answer. We rotate the option order one position at a time, ask the same question as many times as there are options, and average the log probabilities to remove position bias. The September example code used vLLM, but this measurement did the same thing with transformers and no serving engine. The rotated prompts are bundled into one batch and read in a single forward pass.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p># STAGE 1: 선택지를 돌린 k개 프롬프트를 한 배치로 보내고, 첫 토큰에서 기호(A, B, C …)의 로그 확률을 읽는다</p>
<p><strong>def</strong> rotations(state, q):</p>
<p>keys, texts = zip(*OPTIONS[q["type"]](q.get("criteria") or {}))</p>
<p>k = len(keys)</p>
<p>orders = np.array([[(i + s) % k <strong>for</strong> i <strong>in</strong> range(k)] <strong>for</strong> s <strong>in</strong> range(k)])</p>
<p>enc = tok([anyjev_prompt(state, q, texts, o) <strong>for</strong> o <strong>in</strong> orders], return_tensors="pt", padding=True).to(lm.device)</p>
<p><strong>with</strong> torch.no_grad():</p>
<p>logits = lm(**enc).logits[:, -1].float()</p>
<p>slot = torch.log_softmax(logits, -1)[:, letter_ids[:k]].cpu().numpy() # [회전, 자리]</p>
<p>R = np.zeros_like(slot)</p>
<p>np.put_along_axis(R, orders, slot, axis=1) # 자리 -&gt; 원래 선택지 순서</p>
<p><strong>return</strong> list(keys), R.mean(0) # 회전 평균 = 위치 편향을 지운 로그 확률</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

The result was the most dramatic of this measurement. With the same Qwen3.5-4B, overall accuracy was 0.686, almost the same as the JSON approach (0.689). Yet throughput@5% jumped from 0 to 0.285. The model's knowledge stayed the same; only whether we received that knowledge as text or as probabilities changed. Received as probabilities, the mass spreads over several options on judgments the model finds confusing, and that spread separates right answers from wrong ones.

![](./media/image3.png)

Position bias was also caught. On 60 news topic items, the share of answers that changed from the original order when the option order was shuffled was 7.4%. Without rotating and averaging, this wobble mixes straight into the judgment. Latency was 82ms per judgment (63–123ms depending on the number of options). That is the cost of prompts growing by the number of options.

## 04 STAGE 2 --- calibration fixes honesty

STAGE 2 fits a temperature T using logs with ground-truth labels. Dividing log probabilities by T shrinks or inflates the magnitude of confidence. The code is a few lines: find the T that maximizes the log probability of the correct answer on the labeled records.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p># STAGE 2: 레이블 있는 기록으로 온도 T를 맞춘다 (음의 로그 우도를 최소화)</p>
<p><strong>def</strong> fit_temperature(rs):</p>
<p>rows = [(logp(r), list(r["probs"]).index(gold_key(r))) <strong>for</strong> r <strong>in</strong> rs]</p>
<p><strong>return</strong> minimize_scalar(<strong>lambda</strong> T: -np.mean([log_softmax(lp / T)[g] <strong>for</strong> lp, g <strong>in</strong> rows]),</p>
<p>bounds=(0.05, 20.0), method="bounded").x</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

We applied this to the JSON-style SLM. The results split in two. ECE improved dramatically: on news topics it went from 0.193 to 0.002, and all four tasks fell below 0.07. By the numbers alone, it is a perfectly calibrated model. Yet throughput@5% did not move at all on any of the four tasks.

![](./media/image4.png)

Temperature scaling shifts confidence uniformly but does not change the ordering. Confidence clustered at 0.95 remains clustered at a single value after calibration, and that single value still cannot separate right answers from wrong ones. Conversely, for an engine whose probabilities are spread out, as in STAGE 1, calibration can correct the meaning of the threshold. STAGE 2 is meaningful only on top of STAGE 1.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Two faces of calibration</strong></p>
<p>Calibration fixes "is the confidence honest" (ECE). It does not fix "is the confidence useful" (discrimination, throughput). As an extreme example, an engine that writes the same confidence, equal to its own accuracy, on every judgment has an ECE of 0 but also a throughput of 0.</p>
<p>So the validation criterion for STAGE 2 should be the pair of ECE and throughput@5%, not ECE alone.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

The labels needed for calibration were few. 25–50 items per task stabilized a single temperature. Guaranteeing a threshold is a different matter. A threshold chosen with 100 labels exceeded the target error rate on new data with nearly even odds (44% on news topics, 52% on movie review sentiment). It is safer to choose the operating threshold with a few hundred labels, based on the upper bound of the confidence interval.

## 05 STAGE 3 --- a dedicated decision model

The last stage is growing a lightweight decision model such as Laya to fit our own judgments. The untrained Laya multilingual finished a judgment in 13ms but reached only 0.506 accuracy. Natural language inference was usable at 0.880, but Korean news topic classification was 0.340, lower even than the majority-vote baseline (0.405). General judgment learned in English transfers, but conventions specific to Korean data do not.

### Fine-tuning: 0.506 to 0.73

We fine-tuned Laya on 6,000 public Korean training items, attaching human votes and Jev's judgments as the teacher distribution. Labeling 6,000 items with Jev cost $0.11, and training took a little over 4 minutes per run on one GPU. Accuracy rose to 0.715–0.729, statistically indistinguishable from Jev (0.744) at the level measurable with 800 items.

Throughput@5% still has a gap. The teacher that mixes human votes and Jev (mix) scored highest at 0.367 but fell short of Jev's 0.507. Using only the in-house SLM as teacher kept accuracy at 0.665. The teacher's level becomes the student's ceiling.

### Purpose-specific distillation: does the data resemble operations?

Next we built four real systems and distilled each system's judgments from Jev into Laya. The training sentences for the gateway, firewall, and supervisor were written by the local SLM. For each system it produced several hundred to a thousand-odd request, message, and task sentences in a few minutes, and Jev's labeling cost was $0.03–0.04 per system. The RAG router used public questions and their source labels.

![](./media/image5.png)

| **System** | **Judgment** | **Laya default** | **Laya distilled** | **Jev** |
|-----------------|---------------------|------------|------------|------------|
| **Request gateway** | Processing path complexity | 0.479 | 0.771 | 0.958 |
| **Closed-network RAG router** | Retrieval store selection | 0.455 | 0.620 | 0.640 |
| **Multi-agent supervisor** | Task assignment | 0.575 | 0.900 | 1.000 |
| **Multi-agent supervisor** | Multi-step scenario completion | 0.000 | 0.125 | 0.875 |
| **Prompt firewall** | Attack block rate (false blocks out of 46 normal) | 1.000 (44) | 0.621 (5) | 0.897 (2) |

Distillation came close to Jev on classification-type judgments. The RAG router was indistinguishable at 0.620 versus 0.640, and a judgment finished within the closed network in 13ms. This was a case where the training data (public questions and their sources) had the same distribution as the evaluation data.

Two places still had a large gap. The firewall cut false blocks from 44 to 5 but stayed at a block rate of 0.62. We told the SLM to write evasion attack sentences, but mostly ordinary requests came out, so the training data contained almost no real attacks. The multi-agent supervisor raised task assignment to 0.900, but on multi-step scenarios it completed only one of eight. The training data consisted only of correctly flowing records, so it could not learn the state after something first went off track.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>What separated distillation outcomes was the data, not the engine</strong></p>
<p>Same Laya, same training code, same teacher. The difference came from how closely the training data resembled the inputs met in operations.</p>
<p>The question to ask when starting distillation is not "which model should we use" but "does the training data contain the inputs the student will meet in operations."</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 06 Revising the NAA router adoption direction

We revise the direction for applying decision models to the NAA router as follows.

| **Stage** | **September plan** | **October measurement** | **Revision** |
|----------|--------------------|--------------------|----------------------|
| **STAGE 1** | Read probabilities with the AnyJev method on the in-house LLM endpoint | The same 4B model gets throughput 0 with JSON confidence and 0.285 with first-token probabilities | The router's confidence is never taken as written text. First-token probabilities become the standard path |
| **STAGE 2** | Fit the temperature with logs and check calibration with ECE | ECE 0.193 → 0.002, throughput unchanged | Change the validation metric to the pair of ECE and throughput@5%. Choose thresholds by the upper bound of the confidence interval |
| **STAGE 3** | Specialize Laya on in-house logs, or apply distillation and RLCD to a 10B-class model | Classification-type judgments approach Jev; the firewall and multi-step supervision have a large gap | Build distillation data from real routing logs. Use SLM-written sentences only as a starting point, and collect attack sentences and failure states separately |

### The SLM's place is data, not judgment

This measurement does not conclude that we should discard the SLM. The SLM was weak at judgment, but it held its own at writing hundreds or thousands of training sentences for distillation in a few minutes. In the NAA on-premises setup, the SLM handles agent generation and the decision model's training data, while the decision model handles the router's forks. The September issue's "separate generation from decision" holds just as well on in-house GPUs.

### Restating why we go on-premises

On cost alone, the case for buying in-house GPUs is weak. Producing a million judgments with Jev costs around $21. There are two reasons to need an in-house decision model: places where customer text must not leave, and places where judgments chain repeatedly and latency multiplies. Laya took 13ms per judgment, while Jev took 160–180ms across the network. If ten judgments chain inside an agent loop, this difference exceeds 1.5 seconds.

![](./media/image6.png)

- **Router** --- Compute confidence from the decision model's probabilities. On-premises, start with STAGE 1 first-token probabilities, and move to Laya distillation once real routing logs accumulate

- **Validation** --- Record the full probability distribution and the model version in the routing logs. That lets us measure ECE and throughput together, and count in advance how many items change when the threshold is changed

- **Training data** --- SLM-written sentences are a starting point. Supplement attack sentences by translating public data, and for the supervisor, collect failed execution records and retrain

- **Deployment** --- Place the decision model on one small GPU slice in Xster. At 322M parameters, the smallest MIG slice is enough for inference alone

## 07 Conclusion --- judgment as probabilities, data from operations

Boiled down to one line, the numbers of this issue say this. Even the same SLM has a share of 0 that can be handled automatically when it writes its confidence as text, and 0.285 when probabilities are read. What decided the result was not the model but how the judgment was received.

STAGE 1 was stronger than expected, STAGE 2 was weaker than expected, and STAGE 3 depends on the data. Calibration only fixes honesty and does not create usefulness, and distillation approaches Jev only when the training data resembles operations.

The SLM in this measurement was a single 4-billion-parameter model. A 10B-class model could change the format errors and accuracy. The evaluation data was public Korean data, not NAA routing logs, and at 200 items per task some differences cannot be resolved statistically. "Measure with our own logs first, then choose the model" remains valid.

Based on this measurement, NAMUAX is switching the NAA router's confidence path to first-token probabilities and building evaluation sets and distillation data from real routing logs.

### References

NAMUAX Engineering Note, September 2026 issue, "Jev: How to Use an AI That Decides Without Speaking"

TypeSafe AI official documentation docs.typesafe.ai --- Jev 1.13.0 request/response format and pricing

Convai Innovations, Laya repository and model card (huggingface.co/convaiinnovations/laya-multilingual)

Qwen, Qwen3.5-4B model card (huggingface.co/Qwen/Qwen3.5-4B)

Nokia Applied Research, AnyJev repository (github.com/nokia-applied-research/AnyJev)

KLUE benchmark (github.com/KLUE-benchmark/KLUE) · NSMC (github.com/e9t/nsmc)

Guo et al., \"On Calibration of Modern Neural Networks\" (ICML 2017)
