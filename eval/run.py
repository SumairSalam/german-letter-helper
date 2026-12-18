"""Scores the system against eval/letters.json.

    uv run python -m eval.run facts --split dev      # rule-based facts only, no LLM, takes seconds
    uv run python -m eval.run llm --split dev        # LLM explanations, versions A, B and C

Versions:
    A  LLM only: the letter goes straight to the model
    B  + facts: the model also gets the deadlines and word meanings found by code (no retry)
    C  + value check: invented dates and amounts are sent back for a retry (the app as it is)

Keep the test split for the end. Do not look at its results while changing prompts or rules.
"""

import argparse
import json
import re
import time
from datetime import datetime
from pathlib import Path

from letter_helper import facts, glossary
from letter_helper.graph import DATA_RULE, Explanation, build_graph

HERE = Path(__file__).parent
LETTERS = json.loads((HERE / "letters.json").read_text(encoding="utf-8"))


def load(split: str) -> list[dict]:
    return [letter for letter in LETTERS if split == "all" or letter["split"] == split]


# ---------- Part 1: the rule-based facts (facts.py), no LLM ----------

def score_facts(letter: dict) -> dict:
    found = facts.extract(letter["letter"])
    dates = {d["date"] for d in found["deadlines"] if d["date"]}
    unknown = sum(1 for d in found["deadlines"] if not d["date"])
    return {
        "letter date": found["letter_date"] == letter["letter_date"],
        "deadlines": dates == set(letter["deadlines"]) and unknown == letter["unknown_deadlines"],
        "amounts": set(found["amounts"]) == set(letter["amounts"]),
        "references": set(found["references"]) == set(letter["references"]),
        "high stakes": bool(found["high_stakes"]) == letter["high_stakes"],
    }, found


def run_facts(letters: list[dict]) -> None:
    rows = []
    for letter in letters:
        scores, found = score_facts(letter)
        rows.append(scores)
        for field, ok in scores.items():
            if not ok:
                key = {"letter date": "letter_date", "high stakes": "high_stakes"}.get(field, field)
                got = found[key] if key != "deadlines" else [d["date"] for d in found["deadlines"]]
                print(f"  MISS {letter['id']:<36} {field:<12} expected {letter[key]}  got {got}")
    print_table({"rules": rows}, f"Facts found by code ({len(letters)} letters)")


# ---------- Part 2: the LLM explanation ----------

PAY = re.compile(r"\b(pay|paid|paying|transfer|überweis|zahl)", re.I)


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def score_explanation(letter: dict, explanation: dict) -> dict:
    text = "\n".join([explanation["summary"], *explanation["what_to_do"], explanation["if_ignored"]])
    scores = {}

    # Deadline: the main date (any format) or an accepted phrase such as "14 days".
    main, phrases = letter["main_deadline"], letter["main_deadline_also"]
    if main or phrases:
        dates = facts.find_dates(text)
        hit = bool(main) and (main in dates or f"--{main[5:]}" in dates)
        scores["deadline"] = hit or any(p in text.lower() for p in phrases)

    # Amount: names the amount due, and no sentence asks to pay an amount that is not due.
    # A sentence that names the due amount too may explain the others ("set at X, you pay Y").
    due = letter["amount_due"]
    wrong = [s for s in _sentences(text) if PAY.search(s)
             and any(a in facts.find_amounts(s) for a in letter["not_due"])
             and not (due and due in facts.find_amounts(s))]
    if due or letter["not_due"]:
        scores["amount"] = (due is None or due in facts.find_amounts(text)) and not wrong

    # Invented values: dates, amounts, laws or IBANs that are not in the letter.
    invented = facts.unsupported(text, letter["letter"], extra_dates=letter["deadlines"])
    scores["no invented values"] = not invented
    return scores, {"wrong_pay_sentences": wrong, "invented": invented}


def _local_tools(*calls):
    """The same functions the MCP server wraps, called directly (starting a server per letter is slow)."""
    tools = {"extract_facts": lambda a: facts.extract(a["text"]),
             "explain_terms": lambda a: {"terms": glossary.find_terms(a["text"])}}
    return [tools[name](arguments) for name, arguments in calls]


def explain_a(ask, text: str) -> tuple[dict, int]:
    answer = ask(Explanation, f"""You help an international student understand an official German letter.
Explain it in simple English. Use only information from the letter. Do not guess or add legal advice.
If the letter names several amounts, say what each one is and which one must really be paid now.
{DATA_RULE}

<letter>
{text}
</letter>""")
    return answer.model_dump(), 1


def explain_graph(ask, text: str, max_tries: int) -> tuple[dict, int]:
    graph = build_graph(ask, _local_tools, max_tries=max_tries)
    state = graph.invoke({"letter": text}, {"configurable": {"thread_id": "eval"}})  # stops at review
    return state["explanation"], state["explain_tries"]


VERSIONS = {
    "A": lambda ask, text: explain_a(ask, text),
    "B": lambda ask, text: explain_graph(ask, text, max_tries=1),
    "C": lambda ask, text: explain_graph(ask, text, max_tries=3),
}


def run_llm(letters: list[dict], versions: list[str], split: str) -> None:
    from letter_helper.llm import MODEL, ask

    results, rows = [], {v: [] for v in versions}
    for v in versions:
        for i, letter in enumerate(letters, 1):
            start = time.perf_counter()
            try:
                explanation, tries = VERSIONS[v](ask, letter["letter"])
                scores, details = score_explanation(letter, explanation)
            except Exception as error:  # a broken answer counts as wrong on every measure
                explanation, tries, details = None, 0, {"error": str(error)[:500]}
                scores = {"deadline": False, "amount": False, "no invented values": False}
            seconds = round(time.perf_counter() - start, 1)
            scores["seconds"] = seconds
            rows[v].append(scores)
            results.append({"version": v, "id": letter["id"], "scores": scores, "tries": tries,
                            "explanation": explanation, **details})
            print(f"  {v} {i:>2}/{len(letters)} {letter['id']:<36} {seconds:>6}s  "
                  + " ".join(f"{k}={'ok' if ok else 'WRONG'}" for k, ok in scores.items() if k != "seconds"))
    print_table(rows, f"LLM explanations, {MODEL}, {split} split ({len(letters)} letters)")

    out = HERE / "results" / f"{MODEL.replace(':', '_')}_{split}_{datetime.now():%Y%m%d_%H%M}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"model": MODEL, "split": split, "results": results},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Saved details to {out.relative_to(HERE.parent)}")


# ---------- Report ----------

def print_table(rows: dict[str, list[dict]], title: str) -> None:
    measures = [m for m in next(iter(rows.values()))[0] if m != "seconds"]
    print(f"\n{title}\n")
    print("| Version | " + " | ".join(measures) + " | s/letter |")
    print("|---" * (len(measures) + 2) + "|")
    for name, scored in rows.items():
        cells = []
        for m in measures:
            values = [r[m] for r in scored if m in r]  # a letter without a deadline is not scored on it
            cells.append(f"{sum(values)}/{len(values)} ({100 * sum(values) / len(values):.0f}%)" if values else "-")
        seconds = [r["seconds"] for r in scored if "seconds" in r]
        time_cell = f"{sum(seconds) / len(seconds):.0f}" if seconds else "-"
        print(f"| {name} | " + " | ".join(cells) + f" | {time_cell} |")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("part", choices=["facts", "llm"])
    parser.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    parser.add_argument("--versions", nargs="+", choices=list(VERSIONS), default=list(VERSIONS))
    args = parser.parse_args()
    letters = load(args.split)
    if args.part == "facts":
        run_facts(letters)
    else:
        run_llm(letters, args.versions, args.split)


if __name__ == "__main__":
    main()
