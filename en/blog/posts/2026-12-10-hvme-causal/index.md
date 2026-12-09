---
title: "Introducing hvme, our in-house library: a fast analysis framework that combines a causal engine with a language model"
description: "Introducing hvme, a causal analysis tool that combines a causal engine with a language model"
date: 2026-12-10
categories: [causal-inference, hvme, llm]
---

The name Hvme (pronounced "Hume") comes from the 18th-century Scottish philosopher David Hume (1711--1776). The V in place of the U imitates the way ancient Roman inscriptions carved U as V (HVME). It keeps Hume's name while avoiding overlap with the many products that already use the same name.

The philosopher David Hume was the first to doubt causation thoroughly. In *A Treatise of Human Nature* (1739) and *An Enquiry Concerning Human Understanding* (1748), he asked the following. One ball strikes another, and the second ball moves. But all we actually observe is that "the second event always follows the first." The power by which the first event produces the second is nowhere to be seen. Hume held that what we call causation is really a habit of the mind, formed by repeatedly seeing things occur together. This is the starting point of the "problem of causation" and the "problem of induction" that persist to this day. In the same book, Hume also defined causation this way: "if the first object had not been, the second never had existed." This counterfactual definition, which asks "what would have happened otherwise," led more than 200 years later to David Lewis and Judea Pearl. Pearl's ladder of causation has three rungs: observation (association), intervention, and counterfactuals. hvme handles all three rungs of this ladder, and the top rung is exactly the question Hume posed.

##### Why LLMs need hvme now

Hume's doubt applies to today's large language models (LLMs) with striking precision. An LLM learns from an enormous amount of text which words tend to follow which. In Hume's terms, it is a machine of habit that has learned what "always appears together." So it will smoothly continue the sentence "customers who received a coupon bought more," but it cannot separately work out whether the coupon actually increased purchases. The coupon may have gone first to top customers who already bought a lot. Mistaking correlation for causation is common among people too, but it is harder to notice when an LLM answers in confident sentences.

In causal reasoning evaluations, general-purpose LLMs give plausible answers but have low accuracy. The 9B model we use as our base scored 51.0% on CaLM-lite. If a problem is solved in words alone, it is easy to miss which variables must be controlled when computing the effect of an intervention, or what must be held fixed in a counterfactual question. Such problems are not solved automatically by making the model larger or having it read more text. As Hume said, no amount of observation yields causation from observation alone.

hvme starts by confronting this limitation head-on. It does not try to extract causation from the habits of text. Instead, it writes causal assumptions out explicitly as a graph and leaves the computation to a causal engine with clear rules. The language model reads the question and organizes which variables affect which. Values such as intervention effects and counterfactuals are computed by the engine after it checks the identification conditions. The language model then puts the result into words a person can read. Because the computation is delegated, even the 4B model scores higher than the base 9B model.

hvme does not "solve" Hume's doubt. Which graph is correct must still be judged from data and domain knowledge. What hvme does is lay bare what was assumed and what is computed under those assumptions. If an assumption is wrong, you can point to where it is wrong, and if an answer is wrong, you can trace back to the step where it went wrong. Turning the doubt Hume left us into a form that can be verified, rather than hiding it, is the meaning we put into this name.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>hvme at a glance</strong></p>
<p><strong>Components</strong> — A causal engine that computes effects on a causal graph, and a language model that reads a person's question and passes it to the engine.</p>
<p><strong>Release</strong> — First published on PyPI on November 23, 2026; the current version is 0.1.2. Both code and models are under Apache-2.0.</p>
<p><strong>Models</strong> — Four models trained on the open model Qwen3.5 (LM 9B, LM 4B, Fast 4B, Router 4B) can be downloaded from Hugging Face. They also accept Korean questions.</p>
<p><strong>Performance</strong> — In our own measurements, hvme LM 9B reaches 91.8% accuracy on CaLM-lite and 75.7% on CauGym. The base model of the same size scored 51.0% and 31.3%, respectively. The average of the two evaluations rose from 41.1% to 83.7%.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 01 hvme overview --- an engine that computes, a language model that interprets

hvme consists of two parts. One is the **causal engine** and the other is the **language model**. The engine computes effects mathematically on a causal graph, and the language model acts as the interpreter between words and computation.

Graphs are built from tables and documents. hvme stores them in a format called HCG (Hvme Causal Graph), and for each edge connecting variables it records the basis: a data test, a sentence in a document, or the language model's prior knowledge. A graph that has been built is checked against the data before it is used.

### Three levels of causal questions

Causal questions fall into three levels. Each level requires different computation and data. So hvme first determines which level a question belongs to, and then answers with the matching method.

| **Level** | **What it asks** | **In terms of coupons** |
|-------------|----------------------------|-------------------------------|
| **Association** | Do the two move together? | Did customers who received a coupon buy more? |
| **Intervention** | If we change something, does the outcome change? | If we give out coupons, will sales rise? |
| **Counterfactual** | What would have happened otherwise? | If we had not given that customer a coupon back then, would they still have bought? |

## 02 How it works --- read, compute, explain

hvme's language model does not make up answers on its own. It first reads the question, translates it into variables, a causal graph, and probabilities, and calls the engine. When the engine finds the variables to adjust for and computes the effect, the language model writes the result out as an answer a person can read, along with its basis.

![The three steps hvme takes to answer a question: read, compute, conclude](./media/image1.png)

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Example answer to a coupon question</strong></p>
<p>“Season affects both coupon issuance and sales, so season must be adjusted for. The adjusted coupon effect is +3.2%p in sales, and it passed the refutation tests.”</p>
<p>※ +3.2%p is an illustrative figure to aid explanation.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

The answer comes with the adjusted variables, the assumptions relied on, and the causal path. It also includes bootstrap confidence intervals, refutation tests, and graph validation results, and if experimental data exist, it includes the comparison against the estimate. If a conclusion is wrong, you can trace back to see where it went wrong.

The effect of delegating the computation to the engine also shows up in the numbers. Compared with the base model of the same size solving problems alone, hvme LM 9B, which calls the engine, scores more than 40 points higher on CaLM-lite and CauGym.

![Accuracy comparison of base Qwen3.5-9B and hvme LM 9B](./media/image2.png)

## 03 Benchmarks --- the 4B model beats the base 9B

We verified performance on six causal reasoning benchmarks. CaLM-lite covers 45 English causal tasks, and CauGym covers seven types of causal effect computation, such as intervention effects and counterfactuals. CLadder consists of causal reasoning items that evenly cover the three levels of questions, and Corr2Cause asks whether causation can be derived from independence and dependence relations among variables. KoCLadder and KoCorr2Cause are machine-translated Korean versions of the latter two.

On the three evaluations where comparison with the base model is possible, hvme, which calls the engine, scores higher even with the lightweight 4B model than the base 9B model, which is more than twice its size. The gap is largest on CauGym, which requires heavy computation, and smallest on CLadder, where the base model also solves a fair share. Korean results vary by evaluation. On KoCorr2Cause the score equals the English one, while on KoCLadder it is lower than in English. We return to this in Section 06.

![Accuracy by model on four benchmarks](./media/image3.png)

Detailed figures are in the table below. All values were measured by the AI division running the evaluations directly; the base model solved without tools and hvme solved by calling the engine.

| **Evaluation** | **Base Qwen3.5-9B** | **hvme LM 9B** |
|--------------------------------------|-----------------|-----------------|
| **CaLM-lite (45 English tasks × 30 items)** | 51.0% | 91.8% |
| **CauGym (6 sets × 7 types × 15 items)** | 31.3% | 75.7% |
| **Average of the two above (target metric)** | 41.1% | 83.7% |
| **CLadder 150 (causal reasoning items)** | 86.7% | 90.0% |
| **Corr2Cause 300 (accuracy / F1)** | --- | 98.0% / 0.923 |
| **KoCLadder (528 Korean items, 3-run average)** | --- | 78.7% |
| **KoCorr2Cause (1,157 Korean items, 3-run average)** | --- | 97.6% |

The base model value for CLadder is the result of using a step-by-step reasoning prompt (CausalCoT). hvme Fast 4B, a model dedicated to judgments, recorded 84.3% on 600 CLadder items and 75.1% on 2,500 CauGym yes/no items with a single computation. The rate at which hvme Router 4B correctly identified the level of a question was 99.7% on CLadder and 98.7% on KoCLadder.

General capabilities were preserved even after teaching causal reasoning. MATH-500 and KMMLU scores differ from the base model by about 1 point. When retraining, CLadder 150 fluctuates by up to 8 items and KMMLU by up to 2 points, so differences smaller than that are treated as noise. The raw figures are in the repository's bench folder.

## 04 Applications --- where candidate causes are clear and data has accumulated

hvme delivers results fastest where candidate causes are clear and data has accumulated.

- **Manufacturing** --- Ask "Did the defect rate rise because of the equipment or the material lot?" and "How much would defects fall if we lowered the temperature by 2 degrees?"

- **IT operations** --- Check whether this outage occurred via a memory leak leading to a DB lock, and split the effects by path

- **Marketing and sales** --- Examine whether the correlation between a campaign and sales is really causal, and what must be adjusted for to make a fair comparison

- **Management decisions** --- Review counterfactual questions such as "Would the outcome have been different if we had not introduced that policy?" together with their assumptions

### Three ways to use it

<table>
<colgroup>
<col style="width: 21%" />
<col style="width: 26%" />
<col style="width: 52%" />
</colgroup>
<thead>
<tr>
<th><strong>Method</strong></th>
<th><strong>Best for</strong></th>
<th><strong>Behavior</strong></th>
</tr>
</thead>
<tbody>
<tr>
<td><strong>MCP server and Skills</strong></td>
<td>In-house LLM agents</td>
<td>Attaches hvme through 17 tools and nine skills. The agent writes answers or reports based on the graph and effect estimates</td>
</tr>
<tr>
<td><strong>Judgment API</strong></td>
<td>Batch judgment of many questions</td>
<td>Returns answers to yes/no, multiple-choice, and score questions along with probabilities. Connects directly to dashboards or alerts</td>
</tr>
<tr>
<td><p><strong>Python library</strong></p>
<p>pip install hvme</p></td>
<td>Data analysis</td>
<td>Builds and validates a causal graph from tabular data and estimates effects. Works without a model</td>
</tr>
</tbody>
</table>

### Four models

The models fall into four types according to their use. All were trained on Qwen3.5 and accept Korean questions.

| **Model** | **Hugging Face** | **Role** |
|---------------|----------------------|------------------------------------|
| **hvme LM 9B** | namuax/hvme-lm-9b | Main reasoning model. Reads the question and calls the engine to answer |
| **hvme LM 4B** | namuax/hvme-lm-4b | Lightweight reasoning model. Suited to resource-limited environments |
| **hvme Fast 4B** | namuax/hvme-fast-4b | Judges yes/no, multiple-choice, and score questions in a single computation. Hands off to the LM if confidence is below 0.8 |
| **hvme Router 4B** | namuax/hvme-router-4b | Determines whether a question is at the association, intervention, or counterfactual level. The LM decides if confidence is below 0.9 |

## 05 Usage guide --- from the engine to agents

The source code of Hvme is published on GitHub, the Python library on PyPI, and the models on Hugging Face.

- Code: GitHub (<https://github.com/namuax/hvme>)

- Models: Hugging Face ( <https://huggingface.co/namuax> )

- Library: pip install hvme (<https://pypi.org/project/hvme>)

Following the steps below, you can first try the engine without a GPU, and then go on to connect the models and agents.

### STEP 1. Install

Install from PyPI. Python 3.10 or later is required. The base installation includes the graph, engine, validation, and the item generator (Gym), and runs on CPU alone. Install the rest as needed.

```bash
pip install hvme            # 기본: 그래프, 엔진, 검증 (CPU)
pip install "hvme[mcp]"     # MCP 서버
pip install "hvme[hf]"      # 로컬 Hugging Face 모델
pip install "hvme[vllm]"    # vLLM 등 OpenAI 호환 서버 연결
```

### STEP 2. Try the engine without a GPU

The examples and skills are included in the repository, so download the repository. The example generates data for a marketing scenario, validates the causal graph, and then computes the effect of ad spend on sales. It runs on the engine alone without a language model, so it also runs on a laptop.

```bash
git clone https://github.com/namuax/hvme && cd hvme
HVME_HOME=./hvme_work python examples/01_quickstart.py
```

The execution result included in the repository is as follows. The size of the effect, the confidence interval, and the identification strategy appear together.

```text
strategy: backdoor
answer:   광고비를 1로 바꾸면 매출=1일 확률이 +0.211 (95% 구간 +0.185 ~ +0.241)만큼
          달라진다. 즉 광고비는 매출을 높인다.
```

In Python, you can also call it step by step. Check that the graph fits the data, identify and estimate the effect, and then get an answer to the question. marketing is the name of the graph created earlier, and in place of data.csv you put the path to the table to analyze.

```python
from hvme import api

api.validate_run("marketing", "data.csv")                          # 그래프 검증
api.engine_identify("marketing", "ad_spend", "sales", "data.csv")  # 식별 전략
api.engine_estimate("marketing", "data.csv", "ad_spend", "sales")  # 효과와 신뢰구간
api.engine_counterfactual("marketing", "data.csv", "ad_spend", "sales",
                          "nie", ["web_traffic"])                  # 매개 효과
api.ask("광고비를 늘리면 매출이 오르는가?", "marketing", "data.csv")
```

### STEP 3. Connect a model

To handle questions written in text, you need a language model. Serve hvme LM 9B with vLLM on a GPU server, and set environment variables so that hvme uses that server. The 9B model can be served on a single GPU (40GB or more of memory recommended).

```bash
pip install vllm "hvme[vllm]"
vllm serve namuax/hvme-lm-9b --served-model-name hvme-lm --port 8011

export HVME_LM_URL=http://127.0.0.1:8011/v1
export HVME_LM_NAME=hvme-lm
export HVME_LM=namuax/hvme-lm-9b    # 토크나이저를 읽는 데 쓴다
```

The judgment model and router are downloaded automatically from Hugging Face on first use. To use a model from another repository or a local folder, set its name or path in HVME_FAST and HVME_ROUTER. Because the models run directly, a GPU is recommended.

```bash
pip install "hvme[hf]"

# 내려받은 폴더를 쓰고 싶을 때만
hf download namuax/hvme-fast-4b --local-dir models/hvme-fast-4b
export HVME_FAST=models/hvme-fast-4b
```

### STEP 4. Attach it to an agent

For agents such as Claude Code, register the MCP server and the nine hvme skills. The skills guide the agent to follow the same sequence: "state the assumptions, check the graph, call the tools, interpret the results, and report the limitations." The skills are linked from the downloaded repository.

```bash
mkdir -p ~/.claude/skills
ln -s "$PWD"/skills/hvme-* ~/.claude/skills/
```

Next, register the MCP server. The server provides 17 tools. Always name the server hvme so that it matches the skill text.

```bash
pip install "hvme[mcp]"
claude mcp add hvme -e HVME_HOME=$PWD/hvme_work -- hvme-mcp
```

For other clients that read the server list from JSON, write it as below. To build a graph from documents or analyze free-form questions with an LLM, also set HVME_LLM in env.

```json
{"mcpServers": {"hvme": {"command": "hvme-mcp",
                         "env": {"HVME_HOME": "<작업 폴더 경로>"}}}}
```

Once registered, you can ask the agent in everyday language, such as "Check with data.csv whether the coupon raised sales." The agent picks the appropriate skill and calls the hvme tools in turn.

## 06 Four things to know before using it

hvme is not omnipotent. Know the following four things before using it.

- **Assumptions** --- Conclusions hold only if the graph and assumptions are correct. A graph built from documents depends on the LLM used for extraction, so edges whose only basis is the LLM's prior knowledge must be checked separately. For medical, legal, and policy decisions, a person must always check the graph and assumptions

- **Scope of the engine** --- The engine handles structural causal models (SCMs) made of binary variables and linear relationships. Other forms of causal relationships require other estimators

- **Form of the problem** --- It is strong on problems expressed in variables and probabilities. Extracting causation from events in articles or reports is still weak, and there are times when it cannot translate free-form text into a form the engine accepts

- **Korean** --- On KoCLadder, Korean performance is about 13 points lower than English. The same items score 78.7% in Korean and 91.7% in English

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>When reading the Korean scores</strong></p>
<p>KoCLadder is an evaluation set made by machine translation and passed through automatic checks; not all of it has been reviewed by humans. Results fluctuate by up to about 3 points per run, so we report the average of three measurements.</p>
<p>Looking at the 74 items the model got wrong only in Korean, 22 were translation errors or ambiguous in meaning, and 52 were cases where the model misread correct Korean.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 07 Conclusion --- the engine for numbers, the language model for explanation

To answer whether a coupon raised sales, you must separate what moved together from what caused the change. hvme delegates that computation to the causal engine, and gives the language model the job of translating the question and explaining the result. Because the graph and assumptions come out with the answer, a person can review and correct them.

Going forward, we plan to continue training to improve reading of Korean sentences and reviewing the evaluation sets. To discuss a demo tailored to your team's problem or integration with an in-house agent, contact us below.


## References

* hvme repository v0.1.2 (<https://github.com/namuax/hvme>) · PyPI (<https://pypi.org/project/hvme>)

* hvme models (<https://huggingface.co/namuax>) --- hvme-lm-9b, hvme-lm-4b, hvme-fast-4b, hvme-router-4b

* Qwen, Qwen3.5 model card (<https://huggingface.co/Qwen>)

* Jin et al., "CLadder: Assessing Causal Reasoning in Language Models" (NeurIPS 2023)

* Chen et al., "Causal Evaluation of Language Models" (arXiv:2405.00622, 2024)
