"""One place to choose the LLM. Change it with the HELPER_MODEL variable."""

import os

from langchain.chat_models import init_chat_model

MODEL = os.getenv("HELPER_MODEL", "ollama:llama3.2:3b")
IS_LOCAL = MODEL.startswith("ollama:")


def ask(schema, prompt: str):
    """Ask the LLM and get the answer as an object of the given Pydantic class."""
    options = {"temperature": 0, "num_ctx": 8192} if IS_LOCAL else {"max_tokens": 16000}
    llm = init_chat_model(MODEL, **options)
    return llm.with_structured_output(schema, method="json_schema").invoke(prompt)
