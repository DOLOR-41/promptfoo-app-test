"""
hf_judge.py  —  the "judge" LLM that grades the other apps.

Most DeepEval metrics (faithfulness, answer relevancy, contextual recall/
precision, task completion) work by asking *another* LLM to read your app's
output and score it. That grader is called the "judge". By default DeepEval
wants an OpenAI key for the judge. We don't need one — we point the judge at the
SAME HuggingFace router your apps already use, reusing HF_TOKEN.

Anything inside triple quotes like this is a "docstring" — a comment block that
documents the file/function. Python ignores it at runtime.
"""

# ----------------------------------------------------------------------------
# IMPORTS — pull in code from other files/libraries so we can use it here.
# `import x`        -> use it as  x.something
# `from x import y` -> pull just `y` in, so you can write `y` directly.
# ----------------------------------------------------------------------------
import os                      # `os` = operating system: read environment variables (the HF token).
from pathlib import Path       # `Path` = a tidy way to build/handle file paths across OSes.

from dotenv import load_dotenv # `load_dotenv` reads a .env file and loads its KEY=VALUE lines
                               # into the environment, so os.environ can see HF_TOKEN.
from openai import OpenAI      # `OpenAI` = the client class that talks to any OpenAI-compatible
                               # API. HuggingFace's router speaks that protocol, so we reuse it.

from deepeval.models.base_model import DeepEvalBaseLLM  # The base "template" class DeepEval
                               # expects every custom judge to inherit from. We build on top of it.

# ----------------------------------------------------------------------------
# Load the token. __file__ is THIS file's path. `.resolve()` makes it absolute,
# `.parent.parent` walks up two folders (deepeval_tests -> repo root), and we
# join ".env" onto that. So this finds the repo-root .env no matter where you
# run the script from. After this line, os.environ["HF_TOKEN"] is available.
# ----------------------------------------------------------------------------
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# Which model does the grading. os.environ.get("NAME", default) reads an
# environment variable and falls back to the default if it isn't set. So you can
# override the judge with:  $env:DEEPEVAL_JUDGE_MODEL="Qwen/Qwen2.5-7B-Instruct"
JUDGE_MODEL_ID = os.environ.get("DEEPEVAL_JUDGE_MODEL", "Qwen/Qwen2.5-72B-Instruct")


# ----------------------------------------------------------------------------
# A "class" is a blueprint for an object that bundles data + functions together.
# `class HFJudge(DeepEvalBaseLLM)` means: define a new class called HFJudge that
# INHERITS from DeepEvalBaseLLM — i.e. it's a DeepEval judge, plus our changes.
# The functions defined inside a class are called "methods".
# `self` is the first argument of every method: it means "this particular
# object", and it's how a method reads/sets the object's own data.
# ----------------------------------------------------------------------------
class HFJudge(DeepEvalBaseLLM):
    """A DeepEval judge backed by the HuggingFace OpenAI-compatible router."""

    # __init__ is the "constructor": it runs once when you create an HFJudge().
    # `model_id: str = JUDGE_MODEL_ID` is an argument with a type hint (str =
    # text) and a default value (the model id above).
    def __init__(self, model_id: str = JUDGE_MODEL_ID):
        self._model_id = model_id        # save the model id onto this object for later use.
        super().__init__(model_id)       # `super()` = the parent class (DeepEvalBaseLLM).
                                         # This runs the parent's own setup, which in turn
                                         # calls our load_model() below.

    # DeepEval calls load_model() during setup; whatever we `return` becomes
    # `self.model`. We return a configured OpenAI client pointed at HuggingFace.
    def load_model(self):
        return OpenAI(
            base_url="https://router.huggingface.co/v1",  # send requests to HF's router, not OpenAI.
            api_key=os.environ["HF_TOKEN"],               # authenticate with your HF token.
        )

    # generate() is the one method DeepEval really needs: "given a text prompt,
    # return the model's text answer". `schema=None` lets DeepEval optionally
    # pass a structured-output schema; we accept it but don't need to use it,
    # because DeepEval will parse JSON out of our returned text itself.
    def generate(self, prompt: str, schema=None) -> str:
        # self.model is the OpenAI client from load_model(). This sends a chat
        # request and waits for the reply.
        response = self.model.chat.completions.create(
            model=self._model_id,                                  # which model to use.
            messages=[{"role": "user", "content": prompt}],        # the prompt, as a 1-message chat.
            temperature=0,        # 0 = deterministic: same input -> same grade (good for testing).
            max_tokens=2048,      # cap the length of the reply.
        )
        # Dig the text out of the response object and return it.
        # `or ""` is a safety net: if content is None (empty), use "" instead.
        return response.choices[0].message.content or ""

    # a_generate is the ASYNC version (the "a" = async). DeepEval can run metrics
    # concurrently; that path calls this. `async def` marks an async function.
    # We run everything synchronously, so this just calls the normal generate().
    async def a_generate(self, prompt: str, schema=None) -> str:
        return self.generate(prompt, schema=schema)

    # DeepEval prints this name in its output table.
    def get_model_name(self) -> str:
        return self._model_id


# Create ONE judge object here so every metric in every test file reuses the
# same client/connection instead of making a new one each time.
judge = HFJudge()
