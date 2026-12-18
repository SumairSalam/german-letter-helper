"""Simple English meanings of common words in official German letters."""

# stem to look for (lower case) -> (German term, simple English meaning)
GLOSSARY = {
    "widerspruch": ("Widerspruch", "A formal objection to an authority's decision. It must arrive before the deadline."),
    "einspruch": ("Einspruch", "A formal objection, for example to a tax decision. It must arrive before the deadline."),
    "bescheid": ("Bescheid", "An official written decision. It usually becomes final if you do not object in time."),
    "rechtsbehelfsbelehrung": ("Rechtsbehelfsbelehrung", "The part that explains how, where and until when you can object."),
    "bekanntgabe": ("Bekanntgabe", "The moment the letter legally counts as delivered to you. Many deadlines start here."),
    "aktenzeichen": ("Aktenzeichen", "Your case number. Always quote it when you reply."),
    "mahnung": ("Mahnung", "A reminder that a payment is overdue, often with an extra fee."),
    "säumniszuschlag": ("Säumniszuschlag", "An extra charge for paying late."),
    "vollstreckung": ("Vollstreckung", "Forced collection of a debt, for example from your bank account."),
    "rundfunkbeitr": ("Rundfunkbeitrag", "The public broadcasting fee. It is paid once per flat, not per person."),
    "aufenthaltstitel": ("Aufenthaltstitel", "Your residence permit."),
    "aufenthaltserlaubnis": ("Aufenthaltserlaubnis", "A temporary residence permit, for example for studying."),
    "fiktionsbescheinigung": ("Fiktionsbescheinigung", "A paper that bridges the time until your new permit is decided."),
    "meldebescheinigung": ("Meldebescheinigung", "Proof of your registered address."),
    "immatrikulationsbescheinigung": ("Immatrikulationsbescheinigung", "Proof that you are enrolled at a university."),
    "finanzierungsnachweis": ("Finanzierungsnachweis", "Proof that you have enough money to live on."),
    "sperrkonto": ("Sperrkonto", "A blocked bank account used as proof of money for a visa."),
    "krankenversicherung": ("Krankenversicherung", "Health insurance."),
    "unterlagen": ("Unterlagen", "Documents you are asked to send or bring."),
    "mitwirkungspflicht": ("Mitwirkungspflicht", "Your duty to help the authority, for example by sending documents."),
    "fristverlängerung": ("Fristverlängerung", "More time before a deadline. Ask for it before the deadline ends."),
    "steuererklärung": ("Steuererklärung", "A tax return."),
    "festgesetzt": ("festgesetzt", "Officially set. The amount set is the total, not always what you still have to pay."),
    "nachzahlung": ("Nachzahlung", "Money you still have to pay."),
    "erstattung": ("Erstattung", "Money you get back."),
    "lastschrift": ("Lastschrift", "A direct debit: the other side takes the money from your account."),
    "anhörung": ("Anhörung", "Your chance to give your side before the authority decides."),
}


def find_terms(text: str) -> list[dict]:
    lower = text.lower()
    return [{"term": t, "meaning": m} for stem, (t, m) in GLOSSARY.items() if stem in lower]
