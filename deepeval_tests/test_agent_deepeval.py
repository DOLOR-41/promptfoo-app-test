"""
test_agent_deepeval.py  —  DeepEval suite for the agent app (agent/agent.py).

THE IDEA
--------
promptfoo checks the agent's final text but can't see WHICH tools it called.
A model that guesses "36" without calling `calculate` passes promptfoo but is
actually broken. This script captures the agent's tool-call log (which
promptfoo's provider discards) and checks the agent used the right tools and
actually completed the task.
"""

# ----------------------------------------------------------------------------
# IMPORTS  (same pattern as the RAG file — see that file for the longer notes)
# ----------------------------------------------------------------------------
import os                       # environment variables.
import sys                      # to extend the import search path (sys.path).
from pathlib import Path        # file paths.

# Disable telemetry before importing DeepEval.
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

# Add the agent/ folder to the import path so `from agent import run` works.
_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "agent"))

from agent import run  # noqa: E402  # YOUR app: run(task) executes the agent loop and
                                      # returns a dict with "output" and "tool_calls".

from deepeval import evaluate                         # noqa: E402
# `ToolCall` describes one tool invocation (name + inputs + output). We use it
# both for what the agent actually called and for what we expected it to call.
from deepeval.test_case import LLMTestCase, ToolCall  # noqa: E402
from deepeval.metrics import ToolCorrectnessMetric, TaskCompletionMetric  # noqa: E402
from deepeval.evaluate.configs import (               # noqa: E402
    AsyncConfig,
    DisplayConfig,
    ErrorConfig,
)

from hf_judge import judge  # noqa: E402  # the HuggingFace-backed grader (only TaskCompletion uses it).


# ----------------------------------------------------------------------------
# DATASET — each entry is a task plus the tool(s) we expect the agent to use.
# "expected_tools" is a list of tool NAMES (strings) that the agent's code
# defines: "calculate", "get_current_date", "search_knowledge_base".
# ----------------------------------------------------------------------------
DATASET = [
    {
        "task": "What is 15% of 240?",
        "expected_tools": ["calculate"],
    },
    {
        "task": "What is the square root of 144?",
        "expected_tools": ["calculate"],
    },
    {
        "task": "What day of the week is today?",
        "expected_tools": ["get_current_date"],
    },
    {
        "task": "What is the formula to convert Celsius to Fahrenheit? Then convert 100 C to Fahrenheit.",
        "expected_tools": ["search_knowledge_base"],
    },
]


def build_test_cases() -> list[LLMTestCase]:
    """Run the agent for each task and package the result + tool log for DeepEval."""
    cases: list[LLMTestCase] = []
    for row in DATASET:                  # loop over each {task, expected_tools} dict.
        result = run(row["task"])        # actually run the agent; result is a dict.

        # Convert the app's tool log (a list of dicts like
        #   {"tool": "calculate", "input": {...}, "result": "36"})
        # into DeepEval ToolCall objects. This is a list comprehension that loops
        # over each `tc` (tool call) in result["tool_calls"] and builds a ToolCall.
        tools_called = [
            ToolCall(
                name=tc["tool"],               # which tool was called.
                input_parameters=tc["input"],  # the arguments it was called with.
                output=tc["result"],           # what the tool returned.
            )
            for tc in result["tool_calls"]
        ]

        cases.append(
            LLMTestCase(
                input=row["task"],               # the task we gave the agent.
                actual_output=result["output"],  # the agent's final text answer.
                tools_called=tools_called,       # the tools it ACTUALLY used (built above).
                # The tools we EXPECTED — another list comprehension turning each
                # name string `n` into a ToolCall(name=n).
                expected_tools=[ToolCall(name=n) for n in row["expected_tools"]],
            )
        )
    return cases


def main() -> None:
    metrics = [
        # ToolCorrectness is DETERMINISTIC: it just compares tools_called vs
        # expected_tools by name. No LLM, no HF credits needed for the scoring
        # itself. threshold=0.5 = at least half-right to pass (tune as you like).
        ToolCorrectnessMetric(threshold=0.5),
        # TaskCompletion IS LLM-judged: it asks our judge whether the task was
        # actually accomplished, given the task, tools used, and final answer.
        TaskCompletionMetric(threshold=0.7, model=judge, async_mode=False),
    ]

    evaluate(
        test_cases=build_test_cases(),
        metrics=metrics,
        async_config=AsyncConfig(run_async=False),
        display_config=DisplayConfig(print_results=True, inspect_after_run=False),
        # If the judged TaskCompletion call fails (e.g. HF credits depleted), the
        # deterministic ToolCorrectness score still shows instead of crashing.
        error_config=ErrorConfig(ignore_errors=True),
    )


if __name__ == "__main__":
    main()
