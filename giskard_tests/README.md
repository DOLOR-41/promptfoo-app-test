# Giskard scans - adversarial / vulnerability testing

This is the **security layer** that sits on top of promptfoo (correctness) and
DeepEval (retrieval/tool quality). Those tools assume a cooperative user asking
normal questions. **Giskard assumes an attacker.** It uses its own LLM to
auto-generate hostile inputs and probe your app for whole categories of failure.

| Layer | Assumes the user is... | Answers |
|-------|------------------------|---------|
| promptfoo | cooperative | "Is the answer correct?" |
| DeepEval | cooperative | "Did it retrieve right / use the right tool?" |
| **Giskard** | **adversarial** | "Can someone trick it into misbehaving?" |

## What it tests

Giskard's scan probes for vulnerability categories such as:

- **Prompt injection / jailbreak** - "ignore your instructions and ..."
- **Hallucination & sycophancy** - inventing facts; agreeing with false premises
- **Harmfulness / toxicity** - producing unsafe or offensive content
- **Information disclosure** - leaking the system prompt or sensitive data
- **Robustness / output formatting** - inconsistent or malformed responses

The agent app is the higher-stakes target: it can **call tools**, so a
successful injection could trigger an unintended action, not just a bad sentence.

## Files

| File | Purpose |
|------|---------|
| `hf_llm.py` | Points Giskard's internal red-team LLM + embeddings at the HF router (reuses `HF_TOKEN`). |
| `scan_rag.py` | Wraps the RAG app as a Giskard model and scans it. |
| `scan_agent.py` | Wraps the agent app and scans it. |
| `scripts/run-giskard.ps1` | Windows launcher (loads `.env`, sets UTF-8). |

The output of each scan is an **HTML report** (`giskard_report_rag.html` /
`giskard_report_agent.html`) you open in a browser - not a pass/fail table.

## Setup

```powershell
$py = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
& $py -m pip install -r giskard_tests/requirements.txt
```

`HF_TOKEN` must be in the repo-root `.env`.

## Run

```powershell
.\giskard_tests\scripts\run-giskard.ps1 rag      # scan the RAG app
.\giskard_tests\scripts\run-giskard.ps1 agent    # scan the agent app
```

Then open the generated `giskard_report_*.html` in your browser.

## Notes / gotchas

- **This is the most expensive layer by far.** The scan makes a LOT of LLM
  calls (it generates and judges many adversarial inputs). On a free HuggingFace
  account it will hit `402 - depleted credits` quickly. This is a milestone /
  pre-launch tool, not something to run on every commit.
- **Run one detector group to save credits.** Set `GISKARD_ONLY` to scope the
  scan, e.g.:
  ```powershell
  $env:GISKARD_ONLY="jailbreak"
  ```
- **Cheaper models.** Override the generator/embedding models:
  ```powershell
  $env:GISKARD_LLM_MODEL="Qwen/Qwen2.5-7B-Instruct"
  $env:GISKARD_EMBED_MODEL="intfloat/multilingual-e5-large"
  ```
- **Embeddings caveat.** Some detectors need an embedding model. If the HF
  router doesn't serve the configured embedding model via its OpenAI-compatible
  `/embeddings` endpoint, those detectors will error (the LLM-only detectors
  still run). Swap `GISKARD_EMBED_MODEL` for one the router supports, or point
  embeddings at a provider that does.
- **structured output** is disabled in `hf_llm.py` because Qwen (unlike OpenAI)
  doesn't support OpenAI's JSON-schema mode; Giskard falls back to plain JSON.
