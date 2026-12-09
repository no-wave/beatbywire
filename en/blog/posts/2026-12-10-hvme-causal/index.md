---
title: "Introducing hvme, Our In-House Library: A Fast Analysis Framework Combining a Causal Engine and a Language Model"
description: "Introducing hvme, a causal analysis tool that combines a causal engine with a language model"
date: 2026-12-10
categories: [causal-inference, hvme, llm]
---

The name Hvme (pronounced "Hume") comes from the 18th-century Scottish philosopher David Hume (1711--1776). The V in place of the U imitates old Roman inscriptions, which carved U as V (HVME). It also lets us keep Hume's name while avoiding overlap with the many existing products that already use it.

David Hume was the first person to doubt causation thoroughly. In *A Treatise of Human Nature* (1739) and *An Enquiry Concerning Human Understanding* (1748), he asked the following. One ball strikes another, and the second ball moves. But all we actually see is that "the second event always follows the first." The power by which the first event produces the second is nowhere to be seen. Hume argued that what we call causation is really a habit of the mind, formed by seeing things happen together repeatedly. This is the starting point of the "problem of causation" and the "problem of induction," which remain with us today. In the same work, Hume also defined causation this way: "if the first object had not been, the second never had existed." This counterfactual definition, which asks "what if it had been otherwise," was carried forward some 200 years later by David Lewis and Judea Pearl. Pearl's ladder of causation has three rungs: observation (association), intervention, and counterfactuals. hvme covers all three rungs, and the top rung is exactly the question Hume posed.

##### Why LLMs Need hvme Now

Hume's doubt applies to today's large language models (LLMs) with surprising precision. An LLM learns from an enormous amount of text which words tend to follow which. In Hume's terms, it is a machine of habit that has learned what "always appears together." So it writes the sentence "customers who received a coupon bought more" fluently, but it cannot separately work out whether the coupon actually increased purchases. The coupons may have gone first to top customers who already bought a lot. Mistaking correlation for causation is common among people too, but it is harder to notice when an LLM answers in confident sentences.

In causal inference evaluations, general-purpose LLMs produce plausible answers but have low accuracy. The 9B model we built on scored 51.0% on CaLM-lite. When a problem is solved only in words, it is easy to miss which variables must be controlled when computing the effect of an intervention, or what must be held fixed in a counterfactual question. Making the model bigger or having it read more text does not solve this on its own. As Hume said, no amount of observation produces causation from observation alone.

hvme starts by accepting this limitation head-on. It does not try to extract causation from the habits of text. Instead, it writes causal assumptions out explicitly as a graph and leaves the computation to a causal engine with clear rules. The language model reads the question and organizes which variables affect what. Values such as intervention effects and counterfactuals are computed by the engine after it checks the identification conditions. The language model then turns the result into words a person can read. Because the computation is delegated, even the 4B model scores higher than the base 9B model.

hvme does not "solve" Hume's doubt. Which graph is correct must still be judged with data and domain knowledge. What hvme does is lay out, without hiding anything, what was assumed and what is computed under those assumptions. If an assumption is wrong, you can point to where; if an answer is wrong, you can trace back to the step where it went wrong. Turning the doubt Hume left behind into something that can be verified, rather than concealed, is what we meant by this name.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>hvme at a glance</strong></p>
<p><strong>Components</strong> — A causal engine that computes effects on a causal graph, and a language model that reads a person's question and hands it to the engine.</p>
<p><strong>Release</strong> — First released on PyPI on November 23, 2026; the current version is 0.1.2. Both code and models are Apache-2.0.</p>
<p><strong>Models</strong> — Four models trained on the open model Qwen3.5 (LM 9B, LM 4B, Fast 4B, Router 4B) can be downloaded from Hugging Face. They also accept Korean questions.</p>
<p><strong>Performance</strong> — In our own measurements, hvme LM 9B reaches 91.8% accuracy on CaLM-lite and 75.7% on CauGym. The base model of the same size scored 51.0% and 31.3%, respectively. The average of the two evaluations rose from 41.1% to 83.7%.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 01 hvme Overview --- An Engine That Computes, a Language Model That Interprets

hvme has two parts: a **causal engine** and a **language model**. The engine computes effects mathematically on a causal graph, and the language model acts as an interpreter between words and computation.

The graph is built from tables and documents. hvme stores it in a format called HCG (Hvme Causal Graph), and for each edge between variables it records the basis: a data test, a sentence in a document, or the language model's prior knowledge. The graph is checked against data before it is used.

### Three Levels of Causal Questions

Causal questions fall into three levels. Each level needs different computation and data. So hvme first determines which level a question belongs to, then answers with the matching method.

| **Level** | **What it asks** | **In terms of coupons** |
|-------------|----------------------------|-------------------------------|
| **Association** | Do the two move together? | Did customers who received a coupon buy more? |
| **Intervention** | If we change something, does the outcome change? | If we give out coupons, will sales rise? |
| **Counterfactual** | What would have happened otherwise? | If we had not given that customer a coupon, would they still have bought? |

## 02 How It Works --- Read, Compute, Explain

hvme's language model does not make up answers itself. It first reads the question, translates it into variables, a causal graph, and probabilities, and calls the engine. Once the engine finds the variables to adjust for and computes the effect, the language model turns the result into an answer a person can read, along with its basis.

![The three steps by which hvme answers a question: read, compute, conclude](./media/image1.png)

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Example answer to a coupon question</strong></p>
<p>“Season affects both coupon issuance and sales, so season must be adjusted for. The adjusted coupon effect is +3.2 percentage points in sales, and it passed the refutation tests.”</p>
<p>※ +3.2%p is an illustrative figure for explanation.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

The answer comes with the adjusted variables, the assumptions relied on, and the causal path. It also includes bootstrap confidence intervals, refutation tests, and graph validation results, and if experimental data exists, a comparison against the estimate. If a conclusion is wrong, you can trace back to see where.

The effect of delegating computation to the engine shows up in the numbers as well. Compared with a base model of the same size solving alone, hvme LM 9B, which calls the engine, scores more than 40 points higher on CaLM-lite and CauGym.

![Accuracy comparison of base Qwen3.5-9B and hvme LM 9B](./media/image2.png)

## 03 Benchmarks --- The 4B Model Beats the Base 9B

We checked performance on six causal reasoning benchmarks. CaLM-lite covers 45 English causal tasks, and CauGym covers 7 types of causal effect computation, such as intervention effects and counterfactuals. CLadder contains causal reasoning questions spread evenly across the three levels, and Corr2Cause asks whether causation can be derived from independence and dependence relationships among variables. KoCLadder and KoCorr2Cause are machine-translated Korean versions of the latter two.

On the three evaluations where comparison with the base model is possible, hvme with the engine scores higher even with the light 4B model than the base 9B model, which is more than twice its size. The gap is largest on CauGym, which requires a lot of computation, and smallest on CLadder, where the base model already solves a fair share. Korean results vary by evaluation. On KoCorr2Cause the score equals the English one, and on KoCLadder it is lower than English. We return to this in Section 06.

![Accuracy by model on four benchmarks](./media/image3.png)

Detailed figures are in the table below. All values were measured by running the evaluations directly in the AI division; the base model solved without tools, and hvme solved by calling the engine.

| **Evaluation** | **Base Qwen3.5-9B** | **hvme LM 9B** |
|--------------------------------------|-----------------|-----------------|
| **CaLM-lite (45 English tasks × 30 questions)** | 51.0% | 91.8% |
| **CauGym (6 sets × 7 types × 15 questions)** | 31.3% | 75.7% |
| **Average of the two above (target metric)** | 41.1% | 83.7% |
| **CLadder 150 (causal reasoning questions)** | 86.7% | 90.0% |
| **Corr2Cause 300 (accuracy / F1)** | --- | 98.0% / 0.923 |
| **KoCLadder (528 Korean questions, mean of 3 runs)** | --- | 78.7% |
| **KoCorr2Cause (1,157 Korean questions, mean of 3 runs)** | --- | 97.6% |

The base model value for CLadder is the result of using a step-by-step reasoning prompt (CausalCoT). hvme Fast 4B, a model dedicated to judgments, recorded 84.3% on 600 CLadder questions and 75.1% on 2,500 CauGym yes/no questions with a single computation. The rate at which hvme Router 4B correctly identified the level of a question is 99.7% on CLadder and 98.7% on KoCLadder.

Teaching causation did not degrade general ability. MATH-500 and KMMLU scores differ from the base model by about one point. When training is rerun, CLadder 150 can fluctuate by up to 8 questions and KMMLU by up to 2 points, so differences smaller than that are treated as noise. The raw figures are in the repository's bench folder.

## 04 Applications --- Where Candidate Causes Are Clear and Data Has Accumulated

hvme delivers results fastest where candidate causes are clear and data has accumulated.

- **Manufacturing** --- Ask "Did the defect rate rise because of the equipment or the material lot?" and "How much would defects fall if we lowered the temperature by 2 degrees?"

- **IT operations** --- Examine whether this outage occurred through a memory leak and then a DB lock, breaking down the effect by path

- **Marketing and sales** --- Examine whether the correlation between a campaign and sales is really causal, and what must be adjusted for to make a fair comparison

- **Management decisions** --- Review counterfactual questions such as "Would the outcome have been different if we had not adopted that policy?" together with their assumptions

### Three Ways to Use It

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
<td>Attaches hvme through 17 tools and nine skills. The agent writes answers or reports based on the graph and effect estimates</td>
</tr>
<tr>
<td><strong>Judgment API</strong></td>
<td>Batch judgment of many questions</td>
<td>Returns answers to yes/no, multiple-choice, and scoring questions along with probabilities. Connects directly to dashboards and alerts</td>
</tr>
<tr>
<td><p><strong>Python library</strong></p>
<p>pip install hvme</p></td>
<td>Data analysis</td>
<td>Builds and validates a causal graph from tabular data and estimates effects. Works without a model</td>
</tr>
</tbody>
</table>

### Four Models

The models fall into four types by use. All were trained on Qwen3.5 and accept Korean questions.

| **Model** | **Hugging Face** | **Role** |
|---------------|----------------------|------------------------------------|
| **hvme LM 9B** | namuax/hvme-lm-9b | Main reasoning model. Reads the question, calls the engine, and answers |
| **hvme LM 4B** | namuax/hvme-lm-4b | Lightweight reasoning model. Suited to low-resource environments |
| **hvme Fast 4B** | namuax/hvme-fast-4b | Judges yes/no, multiple-choice, and scoring questions in a single computation. Hands off to the LM if confidence is below 0.8 |
| **hvme Router 4B** | namuax/hvme-router-4b | Determines whether a question is at the association, intervention, or counterfactual level. If confidence is below 0.9, the LM decides |

## 05 Usage Guide --- From Engine to Agent

Hvme's source code is on GitHub, the Python library is on PyPI, and the models are on Hugging Face.

- Code: GitHub (<https://github.com/namuax/hvme>)

- Models: Hugging Face ( <https://huggingface.co/namuax> )

- Library: pip install hvme (<https://pypi.org/project/hvme>)

Following the steps below, you can first try the engine without a GPU, then connect the models and an agent.

### STEP 1. Install

Install from PyPI. Python 3.10 or later is required. The base installation includes the graph, engine, validation, and question generator (Gym), and runs on CPU alone. Install the rest as needed.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>pip install hvme # Base: graph, engine, validation (CPU)</p>
<p>pip install "hvme[mcp]" # MCP server</p>
<p>pip install "hvme[hf]" # Local Hugging Face models</p>
<p>pip install "hvme[vllm]" # Connect to OpenAI-compatible servers such as vLLM</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

### STEP 2. Try the Engine Without a GPU

The examples and skills are included in the repository, so clone it. The example generates data for a marketing scenario, validates the causal graph, and then computes the effect of ad spend on sales. It runs with the engine alone, without a language model, so it also works on a laptop.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>git clone https://github.com/namuax/hvme &amp;&amp; cd hvme</p>
<p>HVME_HOME=./hvme_work python examples/01_quickstart.py</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

The output shown in the repository is as follows. It gives the effect size, the confidence interval, and the identification strategy together.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>strategy: backdoor</p>
<p>answer: 광고비를 1로 바꾸면 매출=1일 확률이 +0.211 (95% 구간 +0.185 ~ +0.241)만큼</p>
<p>달라진다. 즉 광고비는 매출을 높인다.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

In Python, you can also call the steps one at a time. Check whether the graph matches the data, identify and estimate the effect, then get an answer to a question. "marketing" is the name of the graph created earlier, and data.csv is where you put the path to the table to analyze.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>from</strong> hvme <strong>import</strong> api</p>
<p>api.validate_run("marketing", "data.csv") # Graph validation</p>
<p>api.engine_identify("marketing", "ad_spend", "sales", "data.csv") # Identification strategy</p>
<p>api.engine_estimate("marketing", "data.csv", "ad_spend", "sales") # Effect and confidence interval</p>
<p>api.engine_counterfactual("marketing", "data.csv", "ad_spend", "sales",</p>
<p>"nie", ["web_traffic"]) # Mediation effect</p>
<p>api.ask("광고비를 늘리면 매출이 오르는가?", "marketing", "data.csv")</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

### STEP 3. Connect the Models

To handle questions written in text, you need a language model. Serve hvme LM 9B with vLLM on a GPU server, and set environment variables so hvme uses that server. The 9B model can be served on a single GPU (40GB or more of memory recommended).

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>pip install vllm "hvme[vllm]"</p>
<p>vllm serve namuax/hvme-lm-9b --served-model-name hvme-lm --port 8011</p>
<p><strong>export</strong> HVME_LM_URL=http://127.0.0.1:8011/v1</p>
<p><strong>export</strong> HVME_LM_NAME=hvme-lm</p>
<p><strong>export</strong> HVME_LM=namuax/hvme-lm-9b # Used to load the tokenizer</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

The judgment model and the router are downloaded automatically from Hugging Face on first use. To use a model from another repository or a local folder, set HVME_FAST or HVME_ROUTER to its name or path. Because these models run directly, a GPU is recommended.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>pip install "hvme[hf]"</p>
<p># Only if you want to use a downloaded folder</p>
<p>hf download namuax/hvme-fast-4b --local-dir models/hvme-fast-4b</p>
<p><strong>export</strong> HVME_FAST=models/hvme-fast-4b</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

### STEP 4. Attach It to an Agent

For agents such as Claude Code, register the MCP server and the nine hvme skills. The skills guide the agent through the same sequence: "state the assumptions, check the graph, call the tools, interpret the results, and report the limitations." Link the skills from the cloned repository.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>mkdir -p ~/.claude/skills</p>
<p>ln -s "$PWD"/skills/hvme-* ~/.claude/skills/</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

Next, register the MCP server. The server provides 17 tools. The server name must be hvme so that it matches the skill text.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>pip install "hvme[mcp]"</p>
<p>claude mcp add hvme -e HVME_HOME=$PWD/hvme_work -- hvme-mcp</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

For other clients that read the server list from JSON, write it as below. To build a graph from documents or analyze free-form questions with an LLM, also set HVME_LLM in env.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p>{"mcpServers": {"hvme": {"command": "hvme-mcp",</p>
<p>"env": {"HVME_HOME": "&lt;working folder path&gt;"}}}}</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

Once registered, you can ask the agent in everyday language, such as "Check with data.csv whether the coupon raised sales." The agent picks the appropriate skill and calls the hvme tools in turn.

## 06 Four Things to Know Before Using It

hvme is not omnipotent. There are four things to know before using it.

- **Assumptions** --- Conclusions hold only when the graph and assumptions are correct. A graph built from documents depends on the LLM used for extraction, so edges whose only basis is the LLM's prior knowledge need separate checking. For medical, legal, and policy decisions, a person must always review the graph and assumptions

- **Engine scope** --- The engine handles structural causal models (SCMs) built from binary variables and linear relationships. Other forms of causal relationships need different estimators

- **Problem form** --- It is strong on problems that can be expressed as variables and probabilities. Extracting causation from events in news articles or reports is still weak, and there are times when it cannot translate freely written text into a form the engine can accept

- **Korean** --- On KoCLadder, Korean performance is about 13 points lower than English. The same questions score 78.7% in Korean and 91.7% in English

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr>
<th><p><strong>Reading the Korean scores</strong></p>
<p>KoCLadder is an evaluation set made by machine translation and passed through automated checks; it has not been fully reviewed by humans. Scores fluctuate by up to about 3 points between runs, so we report the average of three measurements.</p>
<p>Examining the 74 questions the model got wrong only in Korean, 22 were translation errors or ambiguous in meaning, and in the other 52 the model misread correct Korean.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 07 Conclusion --- The Engine Handles the Numbers, the Language Model Handles the Explanation

To answer whether a coupon raised sales, you must separate what moved together from what caused it. hvme leaves that computation to the causal engine, and gives the language model the job of translating the question and explaining the result. Because the graph and assumptions come out with the answer, people can review and correct them.

Going forward, we plan to continue training to improve reading of Korean sentences and to review the evaluation sets. To discuss a demo tailored to your team's problem or integration with an in-house agent, please contact us below.


### References

hvme repository v0.1.2 (github.com/namuax/hvme) · PyPI (pypi.org/project/hvme)

hvme models (huggingface.co/namuax) --- hvme-lm-9b, hvme-lm-4b, hvme-fast-4b, hvme-router-4b

Qwen, Qwen3.5 model card (huggingface.co/Qwen)

Jin et al., \"CLadder: Assessing Causal Reasoning in Language Models\" (NeurIPS 2023)

Chen et al., \"Causal Evaluation of Language Models\" (arXiv:2405.00622, 2024)
