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
- If the model gets stuck on a sentence, the app tries once more with another prompt. If that fails too, it says so.
- Calculated deadlines count from the date on the letter, which is earlier than the legal deadline usually is.

**The checks do not understand meaning.** A correct number in a wrong sentence passes. For example,
`llama3.2:3b` said that both amounts in the sample tax letter must be paid, although only the smaller one is due.

## Evaluation

`eval/letters.json` holds 24 invented letters with the expected answers: 16 for development and 8 kept
aside for a final test. `eval/run.py` scores three versions, to show what each part of the design adds.
Results for `llama3.2:3b`:

| Version | Deadline: development | Deadline: test | Amount: development | Amount: test | No invented values: all |
|---|---|---|---|---|---|
| A: LLM only | 8/12 (67%) | 6/7 (86%) | 5/9 (56%) | 4/5 (80%) | 23/24 (96%) |
| B: A + facts found by code | 11/12 (92%) | 7/7 (100%) | 4/9 (44%) | 4/5 (80%) | 24/24 (100%) |
| **C: B + value check and retry (the app)** | **12/12 (100%)** | **7/7 (100%)** | 5/9 (56%) | 4/5 (80%) | 24/24 (100%) |

Each score counts only the letters it applies to. "Amount" means that the explanation names the amount
due and does not ask for payment of another one.

- **Deadlines improved:** 14 of 19 with the LLM alone, 19 of 19 with the app.
- **Amounts did not:** 9 of 14 in both. In one test letter the app listed the debt, the fee and their total
  as three separate payments.
- **The rules alone** (no LLM) find all deadlines in 23 of 24 letters.
- **Limits:** the set is small, the letters are invented, and each version ran once. One letter more or
  less changes a test score by 14 to 20 points.

```powershell
uv run python -m eval.run facts --split all   # rules only, takes seconds
uv run python -m eval.run llm --split dev     # needs Ollama
```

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
- A check that understands meaning, for example which amount is the total
- An evaluation with larger models or real letters
