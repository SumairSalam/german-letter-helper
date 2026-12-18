import pytest

from letter_helper import facts
from letter_helper.mcp_server import ROOT


def sample(name):
    return facts.extract((ROOT / "samples" / f"{name}.txt").read_text(encoding="utf-8"))


def test_stated_deadline():
    f = sample("auslaenderbehoerde")
    assert f["letter_date"] == "2026-12-07"
    assert [d["date"] for d in f["deadlines"]] == ["2027-01-08"]
    assert f["amounts"] == ["93.00 EUR"]
    assert f["references"] == ["Aktenzeichen: ABH-2026/04711"]
    assert "a rejected application" in f["high_stakes"]


def test_tax_letter_has_payment_and_objection_deadlines():
    f = sample("finanzamt")
    # one month after 2 Dec is Saturday 2 Jan 2027, so the cautious date is Friday
    assert [d["date"] for d in f["deadlines"]] == ["2027-01-11", "2027-01-01"]
    assert f["amounts"] == ["212.30 EUR", "1248.50 EUR"]
    assert "Nachzahlung von 212,30" in f["amount_phrases"][1]["phrase"]


def test_relative_days_and_spelled_month():
    f = sample("rundfunkbeitrag")
    assert f["letter_date"] == "2026-12-01"
    assert [d["date"] for d in f["deadlines"]] == ["2026-12-15"]
    assert f["references"] == ["Beitragsnummer: 123 456 789"]


def test_unknown_letter_date_is_not_guessed():
    f = facts.extract("Sehr geehrte Damen und Herren,\nIhr Schreiben vom 01.10.2026. Antworten Sie binnen zwei Wochen.")
    assert f["letter_date"] is None
    assert f["deadlines"][0]["date"] is None


def test_announcement_is_not_a_termination():
    assert facts.extract("Ankündigung einer Wartung")["high_stakes"] == []
    assert facts.extract("Kündigung Ihres Mietvertrags")["high_stakes"] == ["a termination"]


@pytest.mark.parametrize("start,n,unit,expected", [
    ("2027-01-31", 1, "Monats", "2027-02-26"),  # 28 Feb is a Sunday
    ("2026-12-15", 2, "Wochen", "2026-12-29"),
    ("2026-12-11", 3, "Werktagen", "2026-12-16"),
])
def test_safe_deadline(start, n, unit, expected):
    assert facts.safe_deadline(start, n, unit) == expected


def test_formats_are_compared_by_value():
    letter = "Zahlen Sie 1.248,50 EUR bis zum 08.01.2027 gemäß § 81 AufenthG."
    assert facts.unsupported("Pay €1,248.50 by January 8, 2027 (8 January), see § 81.", letter) == []


def test_invented_details_are_reported():
    letter = "Zahlen Sie 93,00 EUR bis zum 08.01.2027."
    assert facts.unsupported("Pay 39 EUR by 1 August 2027 under § 5.", letter) == [
        "date 2027-08-01", "amount 39.00 EUR", "law reference § 5"]


def test_any_number_label_is_a_reference_but_not_a_phone_number():
    f = facts.extract("Versichertennummer: A123456789\nTelefonnummer: 0123 456789\nHausnummer: 12")
    assert f["references"] == ["Versichertennummer: A123456789"]


def test_spaetestens_am_is_a_stated_deadline():
    f = facts.extract("Bitte zahlen Sie spätestens am 15.01.2027.")
    assert [(d["date"], d["kind"]) for d in f["deadlines"]] == [("2027-01-15", "stated in the letter")]


def test_binnen_einer_frist_von():
    f = facts.extract("Datum: 03.12.2026\nBitte antworten Sie binnen einer Frist von vier Wochen.")
    assert [d["date"] for d in f["deadlines"]] == ["2026-12-31"]


def test_appointment_is_listed():
    f = facts.extract("Bitte erscheinen Sie am 12. Januar 2027 um 9 Uhr. Ihr Schreiben vom 01.12.2026.")
    assert [(d["date"], d["kind"]) for d in f["deadlines"]] == [("2027-01-12", "appointment")]
