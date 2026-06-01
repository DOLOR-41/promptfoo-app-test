# RAG App — Nexus CRM FAQ

BM25 retrieval over a product FAQ + HuggingFace Inference Providers for answer generation.

## Setup

```bash
pip install -r requirements.txt
export HF_TOKEN=hf_...   # Windows: $env:HF_TOKEN="hf_..."
```

Get a free token at huggingface.co → Settings → Access Tokens (read-only token is enough).

## Run manually

```bash
python rag.py "Does Nexus CRM have a mobile app?"
```

## Run promptfoo tests

Requires Node.js and Python 3.12+. Place `HF_TOKEN` in the assignment root `.env` (Inference Providers permission).

Tests use `llm-rubric` for model grading plus `contains` / `icontains` where useful. `HF_TOKEN` must be in the assignment root `.env` (loaded via `commandLineOptions.envPath` in `promptfooconfig.yaml`, or `.\scripts\run-promptfoo.ps1`).

```bash
npx promptfoo eval
# Windows (loads ../.env + PROMPTFOO_PYTHON):
.\scripts\run-promptfoo.ps1
```

View per-assertion pass/fail and grader `reason`: `npx promptfoo view`
