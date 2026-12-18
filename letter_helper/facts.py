"""Plain-Python fact extraction. No LLM here, so these results are repeatable.

The LLM explains the letter; this module decides which dates, amounts and
paragraphs really occur in it.
"""

import calendar
import re
from datetime import date, timedelta

MONTHS = {
    "januar": 1, "january": 1, "februar": 2, "february": 2, "märz": 3, "march": 3,
    "april": 4, "mai": 5, "may": 5, "juni": 6, "june": 6, "juli": 7, "july": 7,
    "august": 8, "september": 9, "oktober": 10, "october": 10,
    "november": 11, "dezember": 12, "december": 12,
}
_MONTH = "|".join(sorted(MONTHS, key=len, reverse=True))

# Each pattern uses the named groups d, m and (optionally) y.
_DATE_PATTERNS = [
    re.compile(r"(?<![\d.])(?P<d>\d{1,2})\.\s?(?P<m>\d{1,2})\.\s?(?P<y>\d{4})(?!\d)"),
    re.compile(r"(?<!\d)(?P<y>\d{4})-(?P<m>\d{2})-(?P<d>\d{2})(?!\d)"),
    re.compile(rf"(?<!\d)(?P<d>\d{{1,2}})(?:\.|st|nd|rd|th)?\s+(?:of\s+)?(?P<m>{_MONTH})\b(?:,?\s+(?P<y>\d{{4}}))?", re.I),
    re.compile(rf"\b(?P<m>{_MONTH})\s+(?P<d>\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(?P<y>\d{{4}}))?", re.I),
]

_NUM = r"(?:\d{1,3}(?:[., ]\d{3})+(?:[.,]\d{2})?|\d+(?:[.,]\d{2})?)(?!\d)"
_AMOUNT = re.compile(rf"(?:€|\bEUR|\bEuro)\s?(?P<a>{_NUM})|(?<![\d.,])(?P<b>{_NUM})\s?(?:€|EUR\b|Euros?\b)", re.I)
_PARAGRAPH = re.compile(r"§+\s*(\d+[a-z]?)")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:\s?\d{4}){4}\s?\d{2}\b")
# Any label ending in -nummer or -zeichen (Versichertennummer, Benutzernummer, ...), but not
# phone, fax, house or bank account numbers: those are not case references.
_REFERENCE = re.compile(
    r"\b(Unser Zeichen|Az\.|(?!Telefon|Fax|Haus|Handy|Mobil|Konto)[A-ZÄÖÜ][\w\-]*(?:nummer|zeichen))"
    r"[ \t]*:?[ \t]*"
    r"([A-Z0-9][A-Za-z0-9./\-]*(?:[ \t][A-Z0-9./\-]*\d[A-Za-z0-9./\-]*)*)"
)

_NUMBER_WORDS = {
    "eines": 1, "einer": 1, "einem": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5,
    "sechs": 6, "sieben": 7, "acht": 8, "zehn": 10, "vierzehn": 14,
}
_RELATIVE = re.compile(
    rf"\b(?:innerhalb|binnen)\s+(?:einer\s+Frist\s+)?(?:von\s+)?(?P<n>\d+|{'|'.join(_NUMBER_WORDS)})\s+"
    r"(?P<unit>Monat(?:s|en|e)?|Wochen?|Werktagen?|Tage[sn]?)\b", re.I)
# "bis zum", "bis spätestens zum", "spätestens am" directly before the date
_UNTIL = re.compile(r"\b(?:bis|spätestens)\s+(?:(?:spätestens|zum|am)\s+)*\Z", re.I)
# "am 12.01.2027 um 9:00 Uhr": an appointment the reader must attend
_APPOINTMENT_AFTER = re.compile(r"\A\s+um\s+\d{1,2}(?:[:.]\d{2})?\s*Uhr", re.I)
# "Datum: " or "Musterstadt, den " directly before the date
_LETTER_DATE_BEFORE = re.compile(
    r"(?:\bDatum[ \t]*:?[ \t]*|^[A-ZÄÖÜ][\wäöüß .\-/()]*,[ \t]*(?:den[ \t]+)?)\Z", re.M)

HIGH_STAKES = {
    "abschieb": "possible deportation", "ausreise": "a duty to leave Germany",
    "abgelehnt": "a rejected application", "ablehnung": "a rejected application",
    "vollstreck": "forced collection of a debt", "gerichtsvollzieher": "a bailiff",
    "mahnbescheid": "a court payment order", "kündigung": "a termination",
    "klage": "possible court action", "anhörung": "a formal hearing before a decision",
    "exmatrikul": "removal from the university", "strafbefehl": "a criminal penalty order",
}


def _iter_dates(text: str):
    for pattern in _DATE_PATTERNS:
        for m in pattern.finditer(text):
            month = m["m"].lower()
            month = MONTHS.get(month) or int(month)
            year = int(m["y"]) if m["y"] else None
            try:
                date(year or 2024, month, int(m["d"]))  # 2024 allows 29 February
            except ValueError:
                continue
            yield m.start(), year or 0, month, int(m["d"]), m.end()


def find_dates(text: str) -> list[str]:
    """Full dates as ISO strings; dates without a year as '--MM-DD'."""
    found = {f"{y}-{m:02}-{d:02}" if y else f"--{m:02}-{d:02}" for _, y, m, d, _ in _iter_dates(text)}
    return sorted(found)


def _to_cents(number: str) -> int:
    cents = re.search(r"[.,](\d{2})$", number)
    whole = number[: cents.start()] if cents else number
    return int(re.sub(r"[., ]", "", whole)) * 100 + (int(cents[1]) if cents else 0)


def find_amounts(text: str) -> list[str]:
    cents = sorted({_to_cents(m["a"] or m["b"]) for m in _AMOUNT.finditer(text)})
    return [f"{c // 100}.{c % 100:02} EUR" for c in cents]


def find_amount_phrases(text: str) -> list[dict]:
    """Each amount with the letter's own words around it."""
    return [{"amount": find_amounts(m[0])[0], "phrase": _context(text, m.start(), m.end())}
            for m in _AMOUNT.finditer(text)]


def find_paragraphs(text: str) -> list[str]:
    return sorted({f"§ {n}" for n in _PARAGRAPH.findall(text)})


def find_letter_date(text: str) -> str | None:
    """Only returns a date that is clearly marked as the letter's own date."""
    for start, y, m, d, _ in sorted(_iter_dates(text)):
        if y and _LETTER_DATE_BEFORE.search(text[:start]):
            return date(y, m, d).isoformat()
    return None


def safe_deadline(letter_date: str, number: int, unit: str) -> str:
    """Cautious deadline: counts from the date printed on the letter.

    The legal period usually starts later, when the letter counts as delivered.
    We ignore that on purpose: acting by this date is early, never late.
    Weekends move back to Friday.
    """
    start, unit = date.fromisoformat(letter_date), unit.lower()
    if unit.startswith("monat"):
        months = start.month - 1 + number
        year, month = start.year + months // 12, months % 12 + 1
        end = date(year, month, min(start.day, calendar.monthrange(year, month)[1]))
    elif unit.startswith("werktag"):
        end, left = start, number
        while left > 0:
            end += timedelta(days=1)
            left -= end.weekday() < 5
    elif unit.startswith(("woche", "tag")):
        end = start + timedelta(days=number * (7 if unit.startswith("woche") else 1))
    else:
        raise ValueError(f"Unknown unit: {unit}")
    while end.weekday() >= 5:
        end -= timedelta(days=1)
    return end.isoformat()


def _context(text: str, start: int, end: int) -> str:
    left, right = max(0, start - 100), min(len(text), end + 100)
    while left > 0 and not text[left - 1].isspace():
        left -= 1
    while right < len(text) and not text[right].isspace():
        right += 1
    return " ".join(text[left:right].split())


def find_deadlines(text: str, letter_date: str | None) -> list[dict]:
    deadlines = []
    for start, y, m, d, end in sorted(_iter_dates(text)):
        if not y:
            continue
        kind = ("stated in the letter" if _UNTIL.search(text[max(0, start - 40):start]) else
                "appointment" if _APPOINTMENT_AFTER.search(text[end:end + 30]) else None)
        if kind:
            deadlines.append({"date": date(y, m, d).isoformat(), "kind": kind,
                              "phrase": _context(text, start, start + 12)})
    for m in _RELATIVE.finditer(text):
        n = _NUMBER_WORDS.get(m["n"].lower()) or int(m["n"])
        deadlines.append({
            "date": safe_deadline(letter_date, n, m["unit"]) if letter_date else None,
            "kind": "calculated, cautious" if letter_date else "letter date unknown",
            "phrase": _context(text, m.start(), m.end()),
        })
    return deadlines


def extract(text: str) -> dict:
    letter_date = find_letter_date(text)
    lower = text.lower().replace("ankündigung", "")  # "announcement", not "termination"
    return {
        "letter_date": letter_date,
        "deadlines": find_deadlines(text, letter_date),
        "dates": find_dates(text),
        "amounts": find_amounts(text),
        "amount_phrases": find_amount_phrases(text),
        "paragraphs": find_paragraphs(text),
        "ibans": [" ".join(i.split()) for i in dict.fromkeys(_IBAN.findall(text))],
        "references": [f"{k}: {v.strip()}" for k, v in dict.fromkeys(_REFERENCE.findall(text))
                       if re.search(r"\d", v)],
        "high_stakes": sorted({why for stem, why in HIGH_STAKES.items() if stem in lower}),
    }


def unsupported(generated: str, *sources: str, extra_dates: list[str] | tuple = ()) -> list[str]:
    """Dates, amounts, paragraphs and IBANs in `generated` that no source contains."""
    source = "\n".join(sources)
    known_dates = {*find_dates(source), *extra_dates}
    known_short = {d[-5:] for d in known_dates}
    problems = []
    for d in find_dates(generated):
        ok = d[-5:] in known_short if d.startswith("--") else (d in known_dates or f"--{d[-5:]}" in known_dates)
        if not ok:
            problems.append(f"date {d}")
    problems += [f"amount {a}" for a in find_amounts(generated) if a not in find_amounts(source)]
    problems += [f"law reference {p}" for p in find_paragraphs(generated) if p not in find_paragraphs(source)]
    known_ibans = {re.sub(r"\s", "", i) for i in _IBAN.findall(source)}
    problems += [f"IBAN {i}" for i in _IBAN.findall(generated) if re.sub(r"\s", "", i) not in known_ibans]
    return problems
