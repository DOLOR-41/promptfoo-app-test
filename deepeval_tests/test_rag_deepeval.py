"""
test_rag_deepeval.py  —  DeepEval suite for the RAG app (rag/rag.py).

THE IDEA
--------
promptfoo only sees the final answer string. This script also captures the FAQ
chunks BM25 retrieved, plus a hand-written "gold" answer, and uses them to score
things promptfoo can't see: was the right chunk retrieved? ranked well? is the
answer grounded in it? does it actually answer the question?
"""

# ----------------------------------------------------------------------------
# IMPORTS
# ----------------------------------------------------------------------------
import os                       # read/set environment variables.
import sys                      # `sys.path` is Python's list of folders to search for imports;
                                # we add the rag/ folder to it below so `import rag` works.
from pathlib import Path        # build file paths cleanly.

# Turn off DeepEval's anonymous telemetry. setdefault = "set this env var ONLY
# if it isn't already set". Must happen before DeepEval is imported, so it's up here.
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

# Figure out the repo root (two folders up from this file) and add the rag/
# folder to Python's import search path. Without this, `from rag import ...`
# below would fail, because rag.py lives in a sibling folder, not next to us.
_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "rag"))   # str(...) converts the Path object to a plain string.

# Now that rag/ is on the path, import the two functions we need FROM your app:
#   answer(question)        -> runs the full RAG pipeline, returns the answer
#   retrieve(question, ...) -> returns just the FAQ chunks BM25 picked
# `# noqa: E402` tells the linter "yes, this import is intentionally not at the
# very top of the file" (it can't be — we had to fix sys.path first).
from rag import answer, retrieve  # noqa: E402

# DeepEval pieces:
from deepeval import evaluate                     # noqa: E402  # the function that runs the suite.
from deepeval.test_case import LLMTestCase        # noqa: E402  # one row of test data (input/output/context).
from deepeval.metrics import (                    # noqa: E402  # the four scorers we'll use.
    FaithfulnessMetric,
    AnswerRelevancyMetric,
    ContextualRecallMetric,
    ContextualPrecisionMetric,
)
from deepeval.evaluate.configs import (           # noqa: E402  # settings objects for evaluate().
    AsyncConfig,                                                # controls concurrency.
    DisplayConfig,                                             # controls console output.
    ErrorConfig,                                              # controls error handling.
)

from hf_judge import judge  # noqa: E402  # our HuggingFace-backed grader from the other file.


# ----------------------------------------------------------------------------
# DATASET — a plain Python list `[ ... ]` of dictionaries `{ ... }`.
# A dict is key/value pairs: {"question": "...", "expected": "..."}.
# `expected` is the correct answer we wrote by hand; metrics compare against it.
# ----------------------------------------------------------------------------
DATASET = [
    {
        "question": "How much does the Pro plan cost?",
        "expected": "The Pro plan costs $49 per month.",
    },
    {
        "question": "Is there a free trial?",
        "expected": "Yes, there is a 14-day free trial on the Pro plan, and no credit card is required.",
    },
    {
        "question": "How many contacts can I store on the Starter plan?",
        "expected": "The Starter plan allows up to 1,000 contacts.",
    },
    {
        "question": "Does Nexus CRM integrate with Slack?",
        "expected": "Yes. The Slack integration is available on the Pro and Enterprise plans.",
    },
]


# `def name(args) -> ReturnType:` defines a function. The `-> list[str]` is a
# type hint saying it returns a list of strings. Type hints are documentation;
# Python doesn't enforce them.
def _format_chunks(chunks: list[dict]) -> list[str]:
    """Turn the retrieved chunk dicts into the plain strings DeepEval wants as
    retrieval_context, mirroring what the app feeds the model."""
    # This is a "list comprehension": `[EXPRESSION for ITEM in LIST]` builds a
    # new list by looping over `chunks` and running the expression on each `c`.
    # The f"..." is an "f-string": text with {placeholders} filled in from
    # variables — here each chunk's section, question, and answer.
    return [f"[{c['section']}] Q: {c['question']}\nA: {c['answer']}" for c in chunks]


def build_test_cases() -> list[LLMTestCase]:
    """Run the real app for each question and package the results into the
    LLMTestCase objects DeepEval grades."""
    cases: list[LLMTestCase] = []        # start with an empty list we'll fill in.
    for row in DATASET:                  # loop over each {question, expected} dict.
        q = row["question"]              # pull the question text out of the dict.

        # Call YOUR app. retrieve() gives the chunks BM25 chose (top 3); answer()
        # runs the whole pipeline and returns a dict with an "answer" key.
        chunks = retrieve(q, top_k=3)
        result = answer(q)

        # Build one test case and append (add) it to our list.
        cases.append(
            LLMTestCase(
                input=q,                                   # the question asked.
                actual_output=result["answer"],           # what the app actually answered.
                expected_output=row["expected"],          # our gold answer.
                retrieval_context=_format_chunks(chunks),  # the chunks retrieval fetched.
            )
        )
    return cases                          # hand the finished list back to the caller.


# `def main()` is just our entry-point function; we call it at the very bottom.
def main() -> None:                       # `-> None` = returns nothing.
    # Build the list of metrics. Each is created with `model=judge` so it grades
    # using our HuggingFace judge, a threshold (pass mark, 0.0–1.0), and
    # async_mode=False so it runs one call at a time (matches our blocking judge).
    metrics = [
        ContextualRecallMetric(threshold=0.7, model=judge, async_mode=False),     # right chunk retrieved?
        ContextualPrecisionMetric(threshold=0.7, model=judge, async_mode=False),  # ranked above noise?
        FaithfulnessMetric(threshold=0.7, model=judge, async_mode=False),         # answer grounded, no hallucination?
        AnswerRelevancyMetric(threshold=0.7, model=judge, async_mode=False),      # answer addresses the question?
    ]

    # evaluate() does the work: runs every metric on every test case and prints a
    # results table. The keyword arguments (name=value) configure it.
    evaluate(
        test_cases=build_test_cases(),                                   # the data (built above).
        metrics=metrics,                                                 # the scorers.
        async_config=AsyncConfig(run_async=False),                       # run sequentially, not in parallel.
        display_config=DisplayConfig(print_results=True, inspect_after_run=False),  # print table; don't open viewer.
        error_config=ErrorConfig(ignore_errors=True),                    # a failed call -> error row, not a crash.
    )


# This line is a Python idiom. `__name__` equals "__main__" only when you run
# this file directly (python test_rag_deepeval.py). If another file imported it,
# this block would NOT run. So: "if run directly, call main()".
if __name__ == "__main__":
    main()
