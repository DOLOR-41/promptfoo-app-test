"""
Agentic application: HuggingFace tool-use loop with three tools.

Tools:
  calculate(expression)        — evaluates a safe math expression
  get_current_date()           — returns today's date and day of week
  search_knowledge_base(query) — searches a small mock knowledge base
"""

import json
import math
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(Path(__file__).parent.parent / ".env")

# ---------------------------------------------------------------------------
# Tool implementations  (unchanged from original)
# ---------------------------------------------------------------------------

def _calculate(expression: str) -> str:
    allowed_names = {k: v for k, v in math.__dict__.items() if not k.startswith("_")}
    allowed_names["abs"] = abs
    allowed_names["round"] = round
    try:
        result = eval(expression, {"__builtins__": {}}, allowed_names)  # noqa: S307
        return str(result)
    except Exception as exc:
        return f"Error evaluating expression: {exc}"


def _get_current_date() -> str:
    return datetime.now().strftime("%A, %B %d, %Y")


_KNOWLEDGE_BASE = {
    "compound interest formula": (
        "Compound interest: A = P(1 + r/n)^(nt). "
        "P = principal, r = annual rate (decimal), n = compounds per year, t = years. "
        "Interest earned = A - P."
    ),
    "bmi formula": (
        "Body Mass Index (BMI) = weight(kg) / height(m)^2. "
        "Underweight: <18.5, Normal: 18.5–24.9, Overweight: 25–29.9, Obese: ≥30."
    ),
    "celsius fahrenheit": (
        "Celsius to Fahrenheit: F = (C × 9/5) + 32. "
        "Fahrenheit to Celsius: C = (F − 32) × 5/9."
    ),
    "time zones": (
        "UTC offsets for major cities: New York UTC-5 (EST) / UTC-4 (EDT), "
        "London UTC+0 (GMT) / UTC+1 (BST), Tokyo UTC+9, Sydney UTC+10/UTC+11."
    ),
    "speed distance time": (
        "Speed = Distance / Time. Distance = Speed × Time. Time = Distance / Speed. "
        "Always keep units consistent (km/h, m/s, mph)."
    ),
}


def _search_knowledge_base(query: str) -> str:
    query_lower = query.lower()
    for key, value in _KNOWLEDGE_BASE.items():
        if any(word in query_lower for word in key.split()):
            return value
    return "No matching entry found in the knowledge base."


# ---------------------------------------------------------------------------
# Tool schema definitions — OpenAI/HuggingFace format
# (Anthropic used "input_schema"; OpenAI/HF uses "function.parameters")
# ---------------------------------------------------------------------------

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "calculate",
            "description": (
                "Evaluates a mathematical expression and returns the numeric result. "
                "Supports arithmetic operators, parentheses, and functions from Python's math "
                "module (e.g. sqrt, log, pow, sin, cos, pi, e). "
                "Example input: '1000 * (1 + 0.05/1)**(1*3) - 1000'"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "A valid mathematical expression to evaluate.",
                    }
                },
                "required": ["expression"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_current_date",
            "description": "Returns today's date and day of the week.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_knowledge_base",
            "description": (
                "Searches a small knowledge base of formulas and reference information. "
                "Topics: compound interest, BMI, temperature conversion, time zones, "
                "speed/distance/time."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The topic or question to look up.",
                    }
                },
                "required": ["query"],
            },
        },
    },
]

# ---------------------------------------------------------------------------
# Tool dispatcher  (unchanged from original)
# ---------------------------------------------------------------------------

def _dispatch(tool_name: str, tool_input: dict) -> str:
    if tool_name == "calculate":
        return _calculate(tool_input["expression"])
    if tool_name == "get_current_date":
        return _get_current_date()
    if tool_name == "search_knowledge_base":
        return _search_knowledge_base(tool_input["query"])
    return f"Unknown tool: {tool_name}"


# ---------------------------------------------------------------------------
# Agent loop — OpenAI/HuggingFace message format
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = (
    "You are a helpful assistant that can perform calculations, look up today's date, "
    "and search a reference knowledge base. Use the available tools whenever they help "
    "you give an accurate answer. Always show your reasoning briefly before giving the "
    "final answer."
)

MAX_ITERATIONS = 10


def run(user_message: str) -> dict:
    """Run the agent loop and return the final text response plus tool call log."""
    client = OpenAI(
        base_url="https://router.huggingface.co/v1",
        api_key=os.environ["HF_TOKEN"],
    )
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]
    tool_calls_log: list[dict] = []

    for _ in range(MAX_ITERATIONS):
        response = client.chat.completions.create(
            model="Qwen/Qwen2.5-72B-Instruct",
            messages=messages,
            tools=TOOLS,
            max_tokens=1024,
        )

        choice = response.choices[0]
        assistant_message = choice.message

        # Append the assistant turn (OpenAI format keeps tool_calls on the message)
        messages.append(
            {
                "role": "assistant",
                "content": assistant_message.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in (assistant_message.tool_calls or [])
                ],
            }
        )

        # No tool calls → final answer
        if not assistant_message.tool_calls:
            return {
                "output": assistant_message.content or "",
                "tool_calls": tool_calls_log,
            }

        # Execute each tool and add results
        for tc in assistant_message.tool_calls:
            tool_input = json.loads(tc.function.arguments or "{}")
            result = _dispatch(tc.function.name, tool_input)
            tool_calls_log.append(
                {"tool": tc.function.name, "input": tool_input, "result": result}
            )
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result,
                }
            )

    return {
        "output": "Agent reached iteration limit without a final answer.",
        "tool_calls": tool_calls_log,
    }


if __name__ == "__main__":
    import sys

    task = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "What is 15% of 240?"
    result = run(task)
    print(result["output"])
    if result["tool_calls"]:
        print("\n--- Tool calls ---")
        for tc in result["tool_calls"]:
            print(f"  {tc['tool']}({json.dumps(tc['input'])}) -> {tc['result']}")
