# German Letter Helper

Explains official German letters in simple English and drafts replies in German.
It never sends anything, and it is **not legal advice**.

## How it works

```
read -> analyse -> explain <-> check -> YOU review -> draft <-> check -> translate back -> YOU approve -> save
        (MCP)       (LLM)     (code)                  (LLM)    (code)        (LLM)                        (MCP)
```

| Concept | Where | What it does |
|---|---|---|
| LLM | `letter_helper/llm.py` | Understands the letter |
| Generative AI | `letter_helper/graph.py` | Writes the explanation, the German reply and its translation |
| MCP | `letter_helper/mcp_server.py` | Tools: read a letter, extract facts, explain terms, calculate a deadline, save a draft |
| LangGraph | `letter_helper/graph.py` | State, retry loops and two stops for human approval |

### Protection against mistakes

- Dates, deadlines, amounts and reference numbers are found by fixed rules (`facts.py`), not by the LLM.
- Dates, amounts, laws and IBANs that the LLM invents go back for correction, up to 3 tries. What remains is shown in red.
- Dates and amounts you give must appear in the draft.
- Every German sentence is translated back separately, so you can check what you would be saying.
- Calculated deadlines count from the date on the letter, which is earlier than the legal deadline usually is.

**The checks do not understand meaning.** A correct number in a wrong sentence passes. For example,
`llama3.2:3b` said that both amounts in the sample tax letter must be paid, although only the smaller one is due.

## Run it

You need [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com) with `llama3.2:3b`.
On Windows, keep the project in a folder with a short path, or the installation can fail.

```powershell
uv sync
uv run streamlit run app.py
```

Tests (no LLM needed): `uv run pytest`

## Use a better model

`llama3.2:3b` is only good enough to try the app. Set `HELPER_MODEL` to `provider:model` before you start it:

```powershell
$env:HELPER_MODEL = "ollama:qwen3:8b"            # local; first run: ollama pull qwen3:8b
$env:HELPER_MODEL = "anthropic:claude-opus-5-5"  # online; first run: uv add langchain-anthropic
```

Online models need an API key and **receive the full text of your letter**. These two have not been tested yet.

## Not included yet

- Photos and scanned PDFs (needs OCR)
- Public holidays in deadline calculation
- A measured evaluation on many letters
