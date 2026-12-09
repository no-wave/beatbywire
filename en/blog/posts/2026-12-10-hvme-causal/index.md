---
title: "Introducing hvme, Our In-House Library: A Fast Analysis Framework Combining a Causal Engine and a Language Model"
description: "Introducing hvme, a causal analysis tool that combines a causal engine with a language model"
date: 2026-12-10
categories: [causal-inference, hvme, llm]
---

The name Hvme (pronounced "Hume") comes from David Hume (1711--1776), the 18th-century Scottish philosopher. The V in place of U imitates the way ancient Roman inscriptions carved U as V (HVME). It also keeps Hume's name while avoiding overlap with the many existing products that already use it.

The philosopher David Hume was the first to doubt causation thoroughly. In *A Treatise of Human Nature* (1739) and *An Enquiry Concerning Human Understanding* (1748), he asked the following. One ball strikes another, and the second ball moves. But all we actually see is that "the second event always follows the first." The power by which the first event produces the second is nowhere to be seen. Hume argued that what we call causation is really a habit of mind formed by seeing things happen together repeatedly. This is the starting point of the "problem of causation" and the "problem of induction" that persist to this day. In the same book, Hume also defined causation this way: "if the first object had not been, the second never had existed." This counterfactual definition, which asks "what if it had not happened?", was taken up some 200 years later by David Lewis and Judea Pearl. Pearl's ladder of causation has three rungs: observation (association), intervention, and counterfactuals. hvme handles all three rungs, and the top rung is exactly the question Hume raised.

##### Why LLMs need hvme now

Hume's doubt applies to today's large language models (LLMs) with striking precision. An LLM learns from an enormous amount of text which words tend to follow which. In Hume's terms, it is a machine of habit that has learned what "always appears together." So it writes the sentence "customers who received a coupon bought more" fluently, but it cannot separately examine whether the coupon actually increased purchases. The coupon may have gone first to top customers who already bought a lot. Mistaking correlation for causation like this is common among people too, but it is harder to notice when an LLM answers in confident prose.

In causal reasoning evaluations, general-purpose LLMs produce plausible answers, but their accuracy is low. The 9B model we use as our base scored 51.0% on CaLM-lite. When a problem is worked through in words alone, it is easy to miss which variables to control for when computing an intervention effect, or what to hold fixed in a counterfactual question. Such problems are not solved automatically by making the model larger or having it read more text. As Hume said, no amount of observation yields causation from observation alone.

hvme starts by accepting this limitation head-on. It does not try to extract causation from the habits of text. Instead, it writes causal assumptions out explicitly as a graph and hands the computation to a causal engine with clear rules. The language model reads the question and organizes which variables affect what. Values such as intervention effects and counterfactuals are computed by the engine after it checks the identification conditions. The language model then translates the result into language people can read. Thanks to this division of labor, even the 4B model scores higher than the base 9B model.

hvme does not "solve" Hume's doubt. Which graph is correct still has to be judged from data and domain knowledge. What hvme does is lay out, without hiding it, what was assumed and what is computed under those assumptions. If an assumption is wrong, you can point to where it is wrong, and if an answer is wrong, you can trace back to the step where it went wrong. Turning the doubt Hume left us into a form that can be verified, rather than concealing it, is the meaning we put into this name.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>hvme at a glance</strong></p>
<p><strong>Components</strong> — A causal engine that computes effects on a causal graph, and a language model that reads people's questions and passes them to the engine.</p>
<p><strong>Release</strong> — First released on PyPI on November 23, 2026; the current version is 0.1.2. Both code and models are under Apache-2.0.</p>
<p><strong>Models</strong> — Four models trained on the open model Qwen3.5 (LM 9B, LM 4B, Fast 4B, Router 4B) can be downloaded from Hugging Face. They also accept questions in Korean.</p>
<p><strong>Performance</strong> — In our own measurements, hvme LM 9B scores 91.8% on CaLM-lite and 75.7% on CauGym. The base model of the same size scored 51.0% and 31.3%, respectively. The average of the two evaluations rose from 41.1% to 83.7%.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 01 hvme overview --- an engine that computes, a language model that interprets

hvme consists of two parts. One is the **causal engine** and the other is the **language model**. The engine computes effects mathematically on a causal graph, and the language model serves as the interpreter between words and computation.

The graph is built from tables and documents. hvme stores it in a format called HCG (Hvme Causal Graph), and for each edge connecting variables it records the basis: a statistical test on the data, a sentence in a document, or the language model's prior knowledge. The graph is checked against data before it is used.

### Three levels of causal questions

Causal questions fall into three levels. Each level requires different computation and data. So hvme first determines which level a question belongs to, then answers it with the matching method.

| **Level** | **What it asks** | **In terms of coupons** |
|-------------|----------------------------|-------------------------------|
| **Association** | Do the two move together? | Did customers who received a coupon buy more? |
| **Intervention** | If we change something, does the outcome change? | Will giving coupons raise sales? |
| **Counterfactual** | What would have happened otherwise? | Would that customer have bought even if we hadn't given them a coupon then? |

## 02 How it works --- read, compute, explain

hvme's language model does not invent answers on its own. It first reads the question, translates it into variables, a causal graph, and probabilities, and calls the engine. Once the engine finds the variables to adjust for and computes the effect, the language model writes out the result, along with its basis, as an answer people can read.

![The three steps hvme takes to answer a question: read, compute, conclude](./media/image1.png)

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Example answer to the coupon question</strong></p>
<p>“Season affects both coupon issuance and sales, so season must be adjusted for. The adjusted coupon effect is +3.2%p in sales, and it passed the refutation tests.”</p>
<p>※ +3.2%p is an illustrative figure to aid explanation.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

The answer comes with the adjusted variables, the assumptions relied on, and the causal paths. Bootstrap confidence intervals, refutation tests, and graph validation results are attached too, and if experimental data exists, the comparison against the estimate is included as well. When a conclusion is wrong, you can trace back to see where it went wrong.

The effect of delegating computation to the engine also shows in the numbers. Compared with the base model of the same size solving problems alone, hvme LM 9B, which calls the engine, scores more than 40 points higher on CaLM-lite and CauGym.

![Accuracy comparison of base Qwen3.5-9B and hvme LM 9B](./media/image2.png)

## 03 Benchmarks --- a 4B model beats the base 9B

We checked performance on six causal reasoning benchmarks. CaLM-lite covers 45 English causal tasks, and CauGym covers 7 types of causal effect computation, such as intervention effects and counterfactuals. CLadder consists of causal reasoning questions that evenly cover the three levels, and Corr2Cause asks whether causation can be derived from independence and dependence relations among variables. KoCLadder and KoCorr2Cause are machine-translated Korean versions of the latter two.

On the three evaluations where comparison with the base model is possible, even the lightweight 4B hvme, which calls the engine, scores higher than the base 9B model, which is more than twice its size. The gap is largest on CauGym, which requires a lot of computation, and smallest on CLadder, which the base model can solve to some extent. Korean results vary by evaluation. On KoCorr2Cause the score matches English, while on KoCLadder it is lower than English. We return to this in Section 06.

![Accuracy by model on four benchmarks](./media/image3.png)

Detailed figures are in the table below. All values were measured by the AI division's own runs; the base model solved problems without tools, and hvme solved them by calling the engine.

| **Evaluation** | **Base Qwen3.5-9B** | **hvme LM 9B** |
|--------------------------------------|-----------------|-----------------|
| **CaLM-lite (45 English tasks × 30 questions)** | 51.0% | 91.8% |
| **CauGym (6 sets × 7 types × 15 questions)** | 31.3% | 75.7% |
| **Average of the two above (target metric)** | 41.1% | 83.7% |
| **CLadder 150 (causal reasoning questions)** | 86.7% | 90.0% |
| **Corr2Cause 300 (accuracy / F1)** | --- | 98.0% / 0.923 |
| **KoCLadder (528 Korean questions, mean of 3 runs)** | --- | 78.7% |
| **KoCorr2Cause (1,157 Korean questions, mean of 3 runs)** | --- | 97.6% |

The base model's CLadder value is the result of using a step-by-step reasoning prompt (CausalCoT). hvme Fast 4B, the judgment-only model, scored 84.3% on 600 CLadder questions and 75.1% on 2,500 CauGym yes/no questions with a single forward computation. hvme Router 4B identified the level of a question correctly 99.7% of the time on CLadder and 98.7% on KoCLadder.

General ability was retained after teaching causation. MATH-500 and KMMLU scores differ from the base model by about 1 point. Retraining can shift CLadder 150 by up to 8 questions and KMMLU by up to 2 points, so differences smaller than that are treated as noise. The raw figures are in the repository's bench folder.

## 04 Applications --- where candidate causes are clear and data has accumulated

hvme delivers results fastest where the candidate causes are clear and data has accumulated.

- **Manufacturing** --- Ask "Did the defect rate rise because of the equipment or the material lot?" and "How much would defects drop if we lowered the temperature by 2 degrees?"

- **IT operations** --- Break down effects by path to see whether this outage occurred through a memory leak and then a DB lock

- **Marketing and sales** --- Examine whether the correlation between a campaign and sales is truly causal, and what must be adjusted for to make a fair comparison

- **Business decisions** --- Review counterfactual questions such as "Would the outcome have been different if we hadn't introduced that policy?" together with their assumptions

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
<th><strong>How it works</strong></th>
</tr>
</thead>
<tbody>
<tr>
<td><strong>MCP server and Skills</strong></td>
<td>In-house LLM agents</td>
<td>Attaches hvme with 17 tools and nine skills. The agent writes answers or reports based on the graph and effect estimates</td>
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
<td>Builds a causal graph from tabular data, validates it, and estimates effects. Works without a model</td>
</tr>
</tbody>
</table>

### Four models

The models fall into four types according to use. All are trained on Qwen3.5 and accept questions in Korean.

| **Model** | **Hugging Face** | **Role** |
|---------------|----------------------|------------------------------------|
| **hvme LM 9B** | namuax/hvme-lm-9b | Main reasoning model. Reads the question, calls the engine, and answers |
| **hvme LM 4B** | namuax/hvme-lm-4b | Lightweight reasoning model. Suited to low-resource environments |
| **hvme Fast 4B** | namuax/hvme-fast-4b | Judges yes/no, choice, and score questions with a single computation. Hands off to the LM if confidence is below 0.8 |
| **hvme Router 4B** | namuax/hvme-router-4b | Determines whether a question is association, intervention, or counterfactual. The LM decides if confidence is below 0.9 |

## 05 User guide --- from engine to agent

Hvme's source code is published on GitHub, the Python library on PyPI, and the models on Hugging Face.

- Code: GitHub (<https://github.com/namuax/hvme>)

- Models: Hugging Face ( <https://huggingface.co/namuax> )

- Library: pip install hvme (<https://pypi.org/project/hvme>)

Following the steps below, you can first try the engine without a GPU, then connect the models and an agent.

### STEP 1. Install

Install from PyPI. Python 3.10 or later is required. The base installation includes the graph, engine, validation, and the question generator (Gym), and runs on CPU alone. Install the rest as needed.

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

The output published in the repository is as follows. It shows the effect size, the confidence interval, and the identification strategy together.

```text
strategy: backdoor
answer:   광고비를 1로 바꾸면 매출=1일 확률이 +0.211 (95% 구간 +0.185 ~ +0.241)만큼
          달라진다. 즉 광고비는 매출을 높인다.
```

In Python, you can also call it step by step. Check that the graph fits the data, identify and estimate the effect, and then get an answer to a question. marketing is the name of the graph created earlier, and in place of data.csv you put the path to the table you want to analyze.

```python
from hvme import api

api.validate_run("marketing", "data.csv")                          # 그래프 검증
api.engine_identify("marketing", "ad_spend", "sales", "data.csv")  # 식별 전략
api.engine_estimate("marketing", "data.csv", "ad_spend", "sales")  # 효과와 신뢰구간
api.engine_counterfactual("marketing", "data.csv", "ad_spend", "sales",
                          "nie", ["web_traffic"])                  # 매개 효과
api.ask("광고비를 늘리면 매출이 오르는가?", "marketing", "data.csv")
```

### STEP 3. Connect the models

A language model is needed to handle questions written in text. Serve hvme LM 9B with vLLM on a GPU server and set environment variables so that hvme uses that server. The 9B model can be served on a single GPU (40GB or more of memory recommended).

```bash
pip install vllm "hvme[vllm]"
vllm serve namuax/hvme-lm-9b --served-model-name hvme-lm --port 8011

export HVME_LM_URL=http://127.0.0.1:8011/v1
export HVME_LM_NAME=hvme-lm
export HVME_LM=namuax/hvme-lm-9b    # 토크나이저를 읽는 데 쓴다
```

The judgment model and the router are downloaded automatically from Hugging Face on first use. To use a model from another repository or a local folder, set HVME_FAST and HVME_ROUTER to its name or path. Since the models run directly, a GPU is recommended.

```bash
pip install "hvme[hf]"

# 내려받은 폴더를 쓰고 싶을 때만
hf download namuax/hvme-fast-4b --local-dir models/hvme-fast-4b
export HVME_FAST=models/hvme-fast-4b
```

### STEP 4. Attach it to an agent

For agents such as Claude Code, register the MCP server and the nine hvme skills. The skills guide the agent to follow the same sequence: "state assumptions, check the graph, call tools, interpret results, and report limitations." Link the skills from the downloaded repository.

```bash
mkdir -p ~/.claude/skills
ln -s "$PWD"/skills/hvme-* ~/.claude/skills/
```

Next, register the MCP server. The server provides 17 tools. The server name must be hvme to match the skill text.

```bash
pip install "hvme[mcp]"
claude mcp add hvme -e HVME_HOME=$PWD/hvme_work -- hvme-mcp
```

For other clients that read the server list from JSON, write it as below. To build graphs from documents or to analyze free-form questions with an LLM, also set HVME_LLM in env.

```json
{"mcpServers": {"hvme": {"command": "hvme-mcp",
                         "env": {"HVME_HOME": "<작업 폴더 경로>"}}}}
```

Once registered, you can ask the agent in everyday language, such as "Check with data.csv whether the coupon raised sales." The agent picks the appropriate skill and calls the hvme tools in turn.

## 06 Four things to know before using it

hvme is not omnipotent. There are four things to know before using it.

- **Assumptions** --- Conclusions hold only when the graph and assumptions are correct. A graph built from documents depends on the LLM used for extraction, so edges whose only basis is the LLM's prior knowledge must be checked separately. For medical, legal, and policy decisions, a person must always review the graph and assumptions

- **Scope of the engine** --- The engine handles structural causal models (SCMs) made of binary variables and linear relationships. Other forms of causal relationship require different estimators

- **Form of the problem** --- It is strong on problems expressed with variables and probabilities. Extracting causation from events in news articles or reports is still weak, and sometimes it cannot convert freely written text into a form the engine accepts

- **Korean** --- On KoCLadder, Korean performance is about 13 points lower than English. The same questions score 78.7% in Korean and 91.7% in English

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>When reading the Korean scores</strong></p>
<p>KoCLadder is an evaluation set made by machine translation and passed through automated checks; it has not been fully reviewed by people. Scores fluctuate by up to about 3 points per run, so we report the mean of three runs.</p>
<p>Examining the 74 questions the model got wrong only in Korean, 22 were translation errors or ambiguous in meaning, and 52 were cases where the model misread correct Korean.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 07 Conclusion --- the engine for numbers, the language model for explanation

To answer whether a coupon raised sales, you have to separate what moved together from what caused the change. hvme hands that computation to the causal engine and gives the language model the job of translating the question and explaining the result. Because the graph and assumptions come out with the answer, people can review and correct them.

Going forward, we plan to continue training to improve the ability to read Korean sentences and to review the evaluation sets. To discuss a demo tailored to your team's problems or integration with an in-house agent, contact us below.


### References

hvme repository v0.1.2 (github.com/namuax/hvme) · PyPI (pypi.org/project/hvme)

hvme models (huggingface.co/namuax) --- hvme-lm-9b, hvme-lm-4b, hvme-fast-4b, hvme-router-4b

Qwen, Qwen3.5 model card (huggingface.co/Qwen)

Jin et al., "CLadder: Assessing Causal Reasoning in Language Models" (NeurIPS 2023)

Chen et al., "Causal Evaluation of Language Models" (arXiv:2405.00622, 2024)
