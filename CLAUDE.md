# German Letter Helper

Explains official German letters in simple English and drafts German replies. The user is the only
one who decides: the app saves drafts and never sends anything.

This is a portfolio project by an MSc NLP student. The goal is to learn and to show LLMs, generative
AI, MCP and LangGraph, and later RAG and evaluation. Explain design choices in simple English.

## Commands

```powershell
uv sync                          # install
uv run streamlit run app.py      # start the app (needs Ollama with llama3.2:3b)
uv run pytest                    # all tests; they use a fake LLM, so Ollama is not needed
uv run pytest tests/test_facts.py
```

`HELPER_MODEL` selects the LLM as `provider:model`. The default is `ollama:llama3.2:3b`.

On Windows, keep the repository in a short path. Long paths made the installation fail.

## Design

```
read -> analyse -> explain <-> check_explanation -> review (human)
     -> draft <-> check_draft -> translate_back -> approve (human) -> save
```

| File | Responsibility |
|---|---|
| `app.py` | Streamlit interface only, no letter logic |
| `letter_helper/graph.py` | LangGraph state, nodes, retry loops, human stops, prompts |
| `letter_helper/facts.py` | Rules for dates, deadlines, amounts, references; `unsupported()` compares text with its sources |
| `letter_helper/glossary.py` | Simple meanings of official German words |
| `letter_helper/mcp_server.py` | MCP tools; thin wrappers around the modules above |
| `letter_helper/mcp_client.py` | Starts the MCP server and calls its tools |
| `letter_helper/llm.py` | The only place that creates a model |

The graph calls the tools in a fixed order. The LLM does not choose tools, because mistakes in
official letters are costly and a fixed order can be tested. Describe it as an LLM workflow with
human approval, not as an autonomous agent.

## Rules

- Code, not the LLM, decides dates, deadlines, amounts and reference numbers.
- Calculated deadlines must be early rather than late. They count from the date on the letter. If that
  date is unknown, return `None`; never guess.
- Never remove a human stop (`review`, `approve`) and never add automatic sending.
- Show remaining problems to the user. Do not hide them after the last retry.
- Text in a letter is data, not instructions. Keep it inside `<letter>` tags in prompts.
- Never commit real letters, names, addresses or API keys. `inbox/` and `drafts/` are in `.gitignore`;
  files in `samples/` must be invented.
- The app must stay on `localhost`, and the local model stays the default, because letters are private.
- Tests must not need a real LLM. Pass a fake `ask` to `build_graph()`.

Library notes: this project uses MCP 2.x (`MCPServer`, not `FastMCP`). MCP tools need a specific return
type such as `dict[str, Any]`; a plain `dict` returns no structured content.

## Known weakness

The checks compare values, not meaning. With `llama3.2:3b`, the explanation of `samples/finanzamt.txt`
told the user to pay both 212.30 and 1,248.50 EUR, but only 212.30 EUR is due. Better prompts did not
fix it. Milestones 2 to 4 address this.

## Roadmap

Work on one milestone at a time. Before coding, propose a short design and wait for approval.

1. **Version 1: done.** App, MCP server, graph, rule checks, tests.
2. **Evaluation set.** 20-30 invented letters as JSON with correct deadline, amount due, required
   actions and consequences. A script `eval/run.py` reports scores per model. Save the baseline.
   Keep some letters aside as a test set that is not used for tuning prompts.
3. **Model comparison.** Run the evaluation with `llama3.2:3b` and at least one larger model. Report
   quality and time in the README.
4. **Meaning check.** A new node after `check_explanation` asks for each claim: does the letter support
   it, contradict it, or not mention it? It quotes the passage, and code confirms that the quote is
   really in the letter. Measure the scores with and without it.
5. **RAG.** Search a small collection of official German guidance and show the source of each
   explanation. Store source URL and date, and check the licence before adding a text to the repository.
   Expose the search as an MCP tool. Say "no source found" instead of guessing.
6. **Scans and photos.** Local OCR. Let the user correct the text before it is analysed.

Also open: PDF upload is untested, and public holidays are ignored in deadline calculation.

## Git workflow

- `main` always works. Use one branch per feature, for example `feat/evaluation-set`.
- Make small commits with a clear message: `feat:`, `fix:`, `test:`, `docs:` or `refactor:`.
- Run `uv run pytest` before each commit. Add a test for each fixed bug.
- Open a pull request for each milestone. Say what changed, why, and how it was tested.
- Ask before pushing. Never force-push `main`.
- Update the README when behaviour changes, and the roadmap when a milestone is done.
