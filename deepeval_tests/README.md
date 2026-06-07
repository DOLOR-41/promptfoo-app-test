# DeepEval suites — complementing promptfoo

These tests add a layer of evaluation **on top of** the existing promptfoo
configs. promptfoo checks the *final answer string* against expected substrings
and an `llm-rubric`. DeepEval instead opens up the parts of each app that
promptfoo's providers throw away — the **retrieved chunks** (RAG) and the
**tool-call log** (agent) — and scores quality dimensions promptfoo can't see.

| Layer | What it sees | What it answers |
|-------|--------------|-----------------|
| promptfoo (existing) | final answer string | "Does the answer contain the right facts?" |
| DeepEval (this folder) | retrieval context + tool calls | "Was the *right context retrieved* / *right tool called*, and is the answer *grounded* in it?" |

## What each metric tests

### RAG app — `test_rag_deepeval.py`
For each question we run the real app, capture its answer **and** the FAQ chunks
BM25 retrieved, and supply a hand-written gold answer. Then:

- **ContextualRecall** — Did retrieval fetch the chunk that actually contains
  the answer? *(grades the BM25 retriever, independent of the LLM)*
- **ContextualPrecision** — Was that relevant chunk ranked above the noise?
- **Faithfulness** — Is every claim in the answer supported by the retrieved
  chunks, or did the model add unsupported "facts"? *(hallucination guard)*
- **AnswerRelevancy** — Does the answer actually address the question?

### Agent app — `test_agent_deepeval.py`
For each task we run the agent and capture which tools it called. Then:

- **ToolCorrectness** — *Deterministic, no LLM.* Did the agent call the tool we
  expected (e.g. `calculate` for "square root of 144", not
  `search_knowledge_base`)? Catches "right answer, wrong/zero tools."
- **TaskCompletion** — *LLM-judged.* Given the task, tools used, and final
  answer, did the agent actually accomplish the goal?

## The judge model — `hf_judge.py`
The LLM-judged metrics need a grader model. Instead of requiring an OpenAI key,
`HFJudge` reuses the **same HuggingFace router and `HF_TOKEN`** your apps use. It
subclasses DeepEval's `DeepEvalBaseLLM` and just returns the model's text;
DeepEval handles the JSON parsing. (`ToolCorrectness` needs no judge at all.)

## Setup

```powershell
$py = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
& $py -m pip install -r deepeval_tests/requirements.txt
```

`HF_TOKEN` must be in the repo-root `.env` (already used by the apps).

## Run

```powershell
# Windows (handles UTF-8 console + loads .env):
.\deepeval_tests\scripts\run-deepeval.ps1          # both suites
.\deepeval_tests\scripts\run-deepeval.ps1 rag      # RAG only
.\deepeval_tests\scripts\run-deepeval.ps1 agent    # agent only
```

Or directly (set `PYTHONUTF8=1` first so rich's emoji output doesn't crash a
cp1252 Windows console):

```powershell
$env:PYTHONUTF8=1
& $py deepeval_tests/test_rag_deepeval.py
```

## Notes / gotchas

- **HuggingFace credits.** Both the apps and the judge call the HF Inference
  Providers router. LLM-judged metrics make several calls per test case, so a
  free account can hit `402 — depleted your monthly included credits` partway
  through. Top up / subscribe, or wait for the monthly reset. `ignore_errors`
  is on, so a failed call shows as an errored row instead of aborting the run.
- **Cheaper judge.** Set `DEEPEVAL_JUDGE_MODEL` to use a smaller grader and save
  credits, e.g. `Qwen/Qwen2.5-7B-Instruct`:
  ```powershell
  $env:DEEPEVAL_JUDGE_MODEL="Qwen/Qwen2.5-7B-Instruct"
  ```
- **Thresholds** are set to `0.7` (and `0.5` for ToolCorrectness). Tune them in
  each script's `main()`.
- Runs synchronously (`run_async=False`) on purpose: the judge uses a blocking
  client and this keeps HF request volume gentle and output deterministic.
