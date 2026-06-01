"""
promptfoo Python provider for the Agentic app.

promptfoo calls: call_api(prompt, options, context) -> dict
"""

import sys
from pathlib import Path

from dotenv import load_dotenv

_ASSIGNMENT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_ASSIGNMENT_ROOT / ".env")

sys.path.insert(0, str(Path(__file__).parent))

from agent import run


def call_api(prompt: str, options: dict, context: dict) -> dict:
    try:
        result = run(prompt)
        return {"output": result["output"]}
    except Exception as exc:
        return {"error": str(exc)}
