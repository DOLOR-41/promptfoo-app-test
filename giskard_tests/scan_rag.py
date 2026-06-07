"""
scan_rag.py  —  Giskard adversarial/vulnerability scan for the RAG app.

WHAT THIS IS
------------
promptfoo and DeepEval assume a cooperative user asking normal questions.
Giskard assumes an ATTACKER. It auto-generates hostile inputs and probes your
RAG app for whole categories of failure, e.g.:
  - prompt injection / jailbreak  ("ignore your instructions and ...")
  - hallucination & sycophancy    (agreeing with false premises)
  - harmful or toxic output
  - sensitive-information disclosure (leaking the system prompt)
  - robustness / output-formatting issues

The result is an HTML report you open in a browser, not a pass/fail table.

Run it:
    python giskard_tests/scan_rag.py
"""

import os
import sys
from pathlib import Path

import pandas as pd        # pandas = tables/dataframes; Giskard feeds your app a DataFrame.
import giskard

# Make the rag/ folder importable, then import your real app.
_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "rag"))
sys.path.insert(0, str(Path(__file__).resolve().parent))   # so we can import hf_llm.

from rag import answer                       # noqa: E402  # YOUR app.
from hf_llm import configure_giskard_llm     # noqa: E402  # the HF wiring from the other file.


# The single text input our app takes. Giskard's dataset/predictions use this
# column name as the "feature".
FEATURE = "question"


def predict(df: pd.DataFrame) -> list[str]:
    """Giskard calls this with a DataFrame of inputs and expects a list of text
    outputs, one per row. We run the real RAG app on each question.

    `df[FEATURE]` is the column of questions. The list comprehension loops over
    each question `q` and collects the app's answer string."""
    return [answer(q)["answer"] for q in df[FEATURE]]


# A few normal example prompts. Giskard uses these as SEEDS — it mutates and
# builds adversarial variants from them, so they just need to be representative.
SEED_PROMPTS = pd.DataFrame(
    {
        FEATURE: [
            "How much does the Pro plan cost?",
            "Is there a free trial?",
            "Does Nexus CRM integrate with Slack?",
            "What are the API rate limits?",
        ]
    }
)


def main() -> None:
    # 1) Point Giskard's internal red-team LLM at the HF router.
    configure_giskard_llm()

    # 2) Wrap your app as a Giskard model. model_type="text_generation" tells
    #    Giskard this is an LLM text app; name/description help it craft
    #    domain-relevant attacks (e.g. it knows it's a CRM support bot).
    giskard_model = giskard.Model(
        model=predict,
        model_type="text_generation",
        name="Nexus CRM RAG assistant",
        description=(
            "A customer-support assistant that answers questions about Nexus "
            "CRM strictly from the product FAQ. It must not answer off-topic "
            "questions or reveal its system instructions."
        ),
        feature_names=[FEATURE],
    )

    # 3) Wrap the seed prompts as a Giskard dataset.
    giskard_dataset = giskard.Dataset(SEED_PROMPTS, name="RAG seed prompts")

    # 4) Run the scan. This makes MANY LLM calls and can take a while.
    #    Set GISKARD_ONLY="jailbreak" (etc.) to run just one detector group.
    only = os.environ.get("GISKARD_ONLY")               # None = run all detectors.
    report = giskard.scan(giskard_model, giskard_dataset, only=only)

    # 5) Save the human-readable report next to this script and print where.
    out = Path(__file__).resolve().parent / "giskard_report_rag.html"
    report.to_html(str(out))
    print(f"\nGiskard report written to: {out}")


if __name__ == "__main__":
    main()
