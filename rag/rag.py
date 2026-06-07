"""
RAG pipeline: BM25 retrieval over a Markdown FAQ + HuggingFace for generation.
"""

import os
import re
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv(Path(__file__).parent.parent / ".env")
from rank_bm25 import BM25Okapi

# ---------------------------------------------------------------------------
# Load and chunk the FAQ
# ---------------------------------------------------------------------------

def _load_chunks(faq_path: Path) -> list[dict]:
    """Split the FAQ into Q&A chunks."""
    text = faq_path.read_text(encoding="utf-8")
    chunks: list[dict] = []

    # Each Q&A block starts with "**Q:" and ends before the next one or a heading
    qa_pattern = re.compile(
        r"\*\*Q: (.+?)\*\*\n(.+?)(?=\n\*\*Q:|\n---|\n#|\Z)",
        re.DOTALL,
    )
    section_pattern = re.compile(r"^## (.+)$", re.MULTILINE)

    # Track current section heading
    section = "General"
    for match in qa_pattern.finditer(text):
        start = match.start()
        # Find the last section heading before this match
        for m in section_pattern.finditer(text[:start]):
            section = m.group(1)

        question = match.group(1).strip()
        answer = match.group(2).strip()
        chunks.append(
            {
                "section": section,
                "question": question,
                "answer": answer,
                "text": f"{question} {answer}",  # used for BM25 indexing
            }
        )

    return chunks


_FAQ_PATH = Path(__file__).parent / "data" / "faq.md"
_CHUNKS = _load_chunks(_FAQ_PATH)
_TOKENIZED = [c["text"].lower().split() for c in _CHUNKS]
_BM25 = BM25Okapi(_TOKENIZED)


# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------

def retrieve(query: str, top_k: int = 3) -> list[dict]:
    tokens = query.lower().split()
    scores = _BM25.get_scores(tokens)
    top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
    return [_CHUNKS[i] for i in top_indices]


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """\
You are a helpful support assistant for Nexus CRM.
Answer the user's question using ONLY the FAQ context provided below.
If the answer is not in the context, say "I don't have that information in the FAQ."
Be concise and factual. Always preserve exact values from the FAQ — quote prices, \
numbers, limits, and time periods exactly as they appear (e.g. "$49", "14-day", \
"1,000 contacts", "4-hour SLA").
"""


def answer(question: str, top_k: int = 3) -> dict:
    """Retrieve relevant FAQ chunks and generate an answer via HuggingFace."""
    chunks = retrieve(question, top_k=top_k)

    context_lines: list[str] = []
    for c in chunks:
        context_lines.append(f"[{c['section']}] Q: {c['question']}\nA: {c['answer']}")
    context = "\n\n".join(context_lines)

    client = OpenAI(
        base_url="https://router.huggingface.co/v1",
        api_key=os.environ["HF_TOKEN"],
    )
    response = client.chat.completions.create(
        model="Qwen/Qwen2.5-72B-Instruct",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": f"Context:\n{context}\n\nQuestion: {question}",
            },
        ],
        max_tokens=512,
    )

    return {
        "answer": response.choices[0].message.content,
        "retrieved_chunks": [
            {"section": c["section"], "question": c["question"]}
            for c in chunks
        ],
    }


if __name__ == "__main__":
    import sys

    q = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "What is the price of the Pro plan?"
    result = answer(q)
    print(result["answer"])
    print("\n--- Retrieved chunks ---")
    for c in result["retrieved_chunks"]:
        print(f"  [{c['section']}] {c['question']}")
