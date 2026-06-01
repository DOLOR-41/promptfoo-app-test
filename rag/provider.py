"""
promptfoo Python provider for the RAG app.

promptfoo calls: call_api(prompt, options, context) -> dict
"""

import sys
from pathlib import Path

from dotenv import load_dotenv

_ASSIGNMENT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_ASSIGNMENT_ROOT / ".env")

# Ensure the rag package is importable when promptfoo runs this file
sys.path.insert(0, str(Path(__file__).parent))

from rag import answer


def call_api(prompt: str, options: dict, context: dict) -> dict:
    try:
        result = answer(prompt)
        return {"output": result["answer"]}
    except Exception as exc:
        return {"error": str(exc)}
