"""Streamlit interface. Run: streamlit run app.py"""

import uuid
from datetime import date
from pathlib import Path

import streamlit as st
from langgraph.types import Command

from letter_helper.graph import TRANSLATION_FAILED, build_graph
from letter_helper.llm import IS_LOCAL, MODEL

ROOT = Path(__file__).parent
st.set_page_config(page_title="German Letter Helper", page_icon="✉️")


def run(value) -> None:
    """Run the graph until it needs the user again (or ends)."""
    config = {"configurable": {"thread_id": st.session_state.thread}}
    try:
        with st.spinner("Working... a local model can take a few minutes."):
            st.session_state.state = st.session_state.graph.invoke(value, config)
        st.session_state.next = st.session_state.graph.get_state(config).next
    except Exception as error:
        st.error(f"That did not work: {error}")
        st.stop()


def start(value: dict) -> None:
    st.session_state.graph = build_graph()
    st.session_state.thread = str(uuid.uuid4())
    run(value)
    st.rerun()


def resume(answer: dict) -> None:
    run(Command(resume=answer))
    st.rerun()


def reset() -> None:
    st.session_state.clear()
    st.rerun()


def choose_letter() -> None:
    pasted, uploaded, sample = st.tabs(["Paste text", "Upload file", "Try a sample"])
    with pasted:
        with st.form("paste"):
            text = st.text_area("German letter", height=250)
            if st.form_submit_button("Explain letter", type="primary"):
                if text.strip():
                    start({"letter": text})
                st.warning("Please paste a letter first.")
    with uploaded:
        file = st.file_uploader("PDF with real text, or .txt (no scans or photos yet)", type=["pdf", "txt"])
        if st.button("Explain letter", key="go_upload", type="primary", disabled=file is None):
            inbox = ROOT / "inbox"
            inbox.mkdir(exist_ok=True)
            path = inbox / f"{uuid.uuid4()}{Path(file.name).suffix.lower()}"
            path.write_bytes(file.getvalue())
            try:
                start({"folder": "inbox", "file_name": path.name})
            finally:
                path.unlink(missing_ok=True)  # do not keep private letters
    with sample:
        names = sorted(p.name for p in (ROOT / "samples").glob("*.txt"))
        name = st.selectbox("Invented sample letters", names)
        if st.button("Explain letter", key="go_sample", type="primary"):
            start({"folder": "samples", "file_name": name})


def show_explanation(state: dict) -> None:
    facts, explanation = state["facts"], state["explanation"]
    if facts["high_stakes"]:
        st.error("**This letter is important.** It mentions " + ", ".join(facts["high_stakes"]) +
                 ". Please also ask a person for advice, such as your university's student advice "
                 "service or a migration advice centre (Migrationsberatung).")

    st.subheader("Found in the letter")
    st.caption("Found by fixed rules, not by AI. Compare them with the original; the rules can miss things.")
    for d in sorted(facts["deadlines"], key=lambda d: d["date"] or ""):
        if d["date"]:
            day = date.fromisoformat(d["date"])
            left = (day - date.today()).days
            when = f"{left} days left" if left > 0 else "today" if left == 0 else f"{-left} days ago"
            st.warning(f"**{day:%d %B %Y}** ({when}), {d['kind']}\n\n_{d['phrase']}_")
        else:
            st.warning(f"**Deadline without a clear date.** Work it out from the letter:\n\n_{d['phrase']}_")
    if any(d["kind"].startswith("calculated") for d in facts["deadlines"]):
        st.caption("Calculated dates count from the date on the letter. The legal deadline may be later, "
                   "but acting by this date is the safe choice.")
    if not facts["deadlines"]:
        st.info("No deadline found. Check the letter yourself to be sure.")
    if len(facts["amounts"]) > 1:
        st.warning("**This letter names several amounts.** They are often parts of each other, so do not add "
                   "them up. The AI can confuse them. Read what the letter says about each one:")
    for a in facts["amount_phrases"]:
        st.write(f"**{a['amount']}:** _{a['phrase']}_")
    for label, key in [("References", "references"), ("IBAN", "ibans"), ("Laws", "paragraphs")]:
        if facts[key]:
            st.write(f"**{label}:** {', '.join(facts[key])}")

    st.subheader("Explanation")
    st.caption("Written by AI. It can be wrong.")
    if state["explain_problems"]:
        st.error("These details are **not in the letter**, so do not trust them: " + ", ".join(state["explain_problems"]))
    st.write(f"**From:** {explanation['sender']}")
    st.write(explanation["summary"])
    if explanation["what_to_do"]:
        st.write("**What to do**")
        st.markdown("\n".join(f"- {step}" for step in explanation["what_to_do"]))
    st.write(f"**If you do nothing:** {explanation['if_ignored']}")
    if state["terms"]:
        with st.expander("German words in this letter"):
            for term in state["terms"]:
                st.write(f"**{term['term']}**: {term['meaning']}")
    with st.expander("Original letter"):
        st.text(state["letter"])


def ask_for_reply() -> None:
    st.subheader("Write a reply")
    with st.form("reply"):
        name = st.text_input("Your name (optional)")
        wishes = st.text_area("What do you want to say? English is fine.",
                              placeholder="I need two more weeks because my insurance proof is late.")
        if st.form_submit_button("Write German draft", type="primary"):
            if wishes.strip():
                resume({"action": "reply", "name": name.strip(), "wishes": wishes.strip()})
            st.warning("Please write what you want to say.")


def approve_reply(state: dict) -> None:
    st.subheader("Check your reply")
    if state["draft_problems"]:
        st.error("The draft contains details that neither you nor the letter gave: "
                 + ", ".join(state["draft_problems"]) + ". Correct them before you use it.")
    if state["draft_missing"]:
        st.warning("You mentioned these, but the draft does not: " + ", ".join(state["draft_missing"]))
    reply = st.text_area("German draft (you can edit it)", state["reply"], height=420)
    st.write("**Is this what you want to say?** Check every sentence.")
    st.write(f"You asked for: _{state['wishes']}_")
    st.table([{"German": p["german"], "Meaning in English": p["english"]} for p in state["back_translation"]])
    if any(p["english"] == TRANSLATION_FAILED for p in state["back_translation"]):
        st.error("Some sentences could not be translated. Ask someone who speaks German to check them "
                 "before you use this reply.")
    st.caption("This translation is of the AI draft. It does not update when you edit the text above.")
    if st.button("Approve and save", type="primary"):
        resume({"action": "save", "reply": reply})
    with st.form("change", clear_on_submit=True):
        feedback = st.text_input("Or describe a change")
        if st.form_submit_button("Rewrite") and feedback.strip():
            resume({"action": "revise", "feedback": feedback.strip()})


st.title("German Letter Helper")
st.write("Understand an official German letter and prepare a reply. This is not legal advice.")
with st.sidebar:
    st.write(f"**Model:** {MODEL}")
    st.write("Letters stay on this computer." if IS_LOCAL else
             "⚠️ Letters are sent to an online AI provider.")
    if MODEL == "ollama:llama3.2:3b":
        st.warning("This is a very small model. It often misunderstands letters. "
                   "Use it to try the app, not for real decisions.")
    if st.button("New letter"):
        reset()

state = st.session_state.get("state")
if not state:
    choose_letter()
else:
    show_explanation(state)
    st.divider()
    waiting_for = st.session_state.next
    if "review" in waiting_for:
        ask_for_reply()
    elif "approve" in waiting_for:
        approve_reply(state)
    elif state.get("saved_to"):
        st.success(f"Saved to {state['saved_to']}. Nothing was sent. Fill in the addresses before sending it.")
        st.download_button("Download reply", state["reply"], "reply.txt")
