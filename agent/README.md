# Agent App — Tool-use Calculator/Planner

Claude Haiku agent with three tools: `calculate`, `get_current_date`, `search_knowledge_base`.

## Setup

```bash
pip install -r requirements.txt
export HF_TOKEN=hf_...   # Windows: $env:HF_TOKEN="hf_..."
```

Get a free token at huggingface.co → Settings → Access Tokens (read-only token is enough).

## Run manually

```bash
python agent.py "What is 15% of 240?"
python agent.py "Calculate compound interest on $1000 at 5% for 3 years"
python agent.py "What day of the week is today?"
```

## Run promptfoo tests

Requires Node.js and Python 3.12+ on PATH (or set `PROMPTFOO_PYTHON`). Place `HF_TOKEN` in the assignment root `.env` (Inference Providers permission). Config loads it via `commandLineOptions.envPath: ../.env`.

Tests use `llm-rubric` for model grading plus `contains` where a fixed string is enough.

```bash
npx promptfoo eval
# Windows:
.\scripts\run-promptfoo.ps1
```

Grader details: `npx promptfoo view` → row details → `llm-rubric` reason.
