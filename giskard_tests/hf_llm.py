"""
hf_llm.py  —  point Giskard's internal LLM at the HuggingFace router.

Giskard's scan is a "red team in a box": it uses an LLM of its own to GENERATE
adversarial inputs (jailbreaks, prompt injections, trick questions) and to JUDGE
your app's responses. By default that internal LLM is OpenAI. This module
reconfigures it to reuse the SAME HuggingFace router + HF_TOKEN your apps use.

Call configure_giskard_llm() once at the top of a scan script, before scanning.

Anything in triple quotes is a docstring (a comment Python ignores at runtime).
"""

import os
from pathlib import Path

from dotenv import load_dotenv
import giskard

# Load HF_TOKEN from the repo-root .env (../ from this folder).
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# The HuggingFace router speaks the OpenAI protocol, so litellm (which Giskard
# uses) can talk to it with the "openai/<model>" prefix + a custom api_base.
HF_API_BASE = "https://router.huggingface.co/v1"

# Models are overridable via environment variables so you can pick cheaper ones.
SCAN_LLM_MODEL = os.environ.get("GISKARD_LLM_MODEL", "Qwen/Qwen2.5-72B-Instruct")
SCAN_EMBED_MODEL = os.environ.get(
    "GISKARD_EMBED_MODEL", "intfloat/multilingual-e5-large"
)


def configure_giskard_llm() -> None:
    """Tell Giskard to use the HF router for both generation and embeddings."""
    token = os.environ["HF_TOKEN"]  # raises a clear error if the token is missing.

    # litellm also reads these env vars as a fallback for "openai/" routing.
    os.environ.setdefault("OPENAI_API_KEY", token)
    os.environ.setdefault("OPENAI_API_BASE", HF_API_BASE)

    # The generator/judge LLM. disable_structured_output=True is important:
    # Qwen (unlike OpenAI) doesn't support OpenAI's JSON-schema "structured
    # output" mode, so we tell Giskard to fall back to plain JSON parsing.
    giskard.llm.set_llm_model(
        f"openai/{SCAN_LLM_MODEL}",
        disable_structured_output=True,
        api_base=HF_API_BASE,
        api_key=token,
    )

    # The embedding model (used by some detectors to compare/cluster texts).
    giskard.llm.set_embedding_model(
        f"openai/{SCAN_EMBED_MODEL}",
        api_base=HF_API_BASE,
        api_key=token,
    )
