"""Runs the workflow with a fake LLM and the real MCP server."""

import pytest
from langgraph.types import Command

from letter_helper.graph import (MAX_TRIES, TRANSLATION_FAILED, Draft, Explanation, Translation, build_graph,
                                 split_sentences)
from letter_helper.mcp_client import call_tools

CONFIG = {"configurable": {"thread_id": "1"}}
LETTER = {"folder": "samples", "file_name": "auslaenderbehoerde.txt"}
REPLY = {"action": "reply", "wishes": "I will send the documents.", "name": "Test Person"}


class FakeLLM:
    def __init__(self, summaries=("Send documents by 8 January 2027.",), bodies=("Ich sende die Unterlagen.",)):
        self.answers = {Explanation: list(summaries), Draft: list(bodies)}
        self.prompts = {Explanation: [], Draft: [], Translation: []}

    def __call__(self, schema, prompt):
        self.prompts[schema].append(prompt)
        if schema is Translation:
            return Translation(english="I am sending the documents.")
        answers = self.answers[schema]
        text = answers.pop(0) if len(answers) > 1 else answers[0]
        if schema is Explanation:
            return Explanation(sender="Ausländerbehörde", summary=text, what_to_do=[], if_ignored="")
        return Draft(subject="Unterlagen", body=text)


def without_saving(*calls):
    return [{"saved_to": "drafts/test.txt"}] if calls[0][0] == "save_draft" else call_tools(*calls)


def start(llm):
    graph = build_graph(llm, without_saving)
    return graph, graph.invoke(LETTER, CONFIG)


def resume(graph, answer):
    return graph.invoke(Command(resume=answer), CONFIG)


def test_full_run_stops_twice_for_the_user():
    graph, state = start(FakeLLM())
    assert graph.get_state(CONFIG).next == ("review",) and "reply" not in state
    state = resume(graph, REPLY)
    assert graph.get_state(CONFIG).next == ("approve",) and "saved_to" not in state
    assert "ABH-2026/04711" in state["reply"]
    assert resume(graph, {"action": "save"})["saved_to"] == "drafts/test.txt"


def test_wrong_date_is_sent_back_and_fixed():
    llm = FakeLLM(summaries=("Send by 8 August 2027.", "Send by 8 January 2027."))
    _, state = start(llm)
    assert state["explain_problems"] == [] and state["explain_tries"] == 2
    assert "2027-08-08" in llm.prompts[Explanation][1]


def test_stubborn_error_stops_and_is_shown():
    _, state = start(FakeLLM(summaries=("Pay 500 EUR.",)))
    assert state["explain_tries"] == MAX_TRIES and state["explain_problems"] == ["amount 500.00 EUR"]


def test_revision_uses_feedback():
    graph, _ = start(FakeLLM(bodies=("Erste Version.", "Ich komme am 05.01.2027.")))
    resume(graph, REPLY)
    state = resume(graph, {"action": "revise", "feedback": "Say I come on 05.01.2027"})
    assert "05.01.2027" in state["reply"] and state["draft_problems"] == []


def test_forgotten_date_is_asked_for_again():
    llm = FakeLLM(bodies=("Ich komme.", "Ich komme am 05.01.2027."))
    graph, _ = start(llm)
    state = resume(graph, REPLY | {"wishes": "I will come on 5 January 2027"})
    assert state["draft_tries"] == 2 and state["draft_missing"] == []
    assert "forgot: date 2027-01-05" in llm.prompts[Draft][1]


def test_invented_sender_is_replaced():
    def llm(schema, prompt):
        return Explanation(sender="International Student", summary="", what_to_do=[], if_ignored="")
    _, state = start(llm)
    assert state["explanation"]["sender"] == "Stadtverwaltung Musterstadt"


def test_every_sentence_is_translated():
    body = "Ich brauche Zeit. Der Nachweis (z. B. Sperrkonto) fehlt am 5. Januar noch. Ist das möglich?"
    assert len(split_sentences(body)) == 3
    graph, _ = start(FakeLLM(bodies=(body,)))
    assert len(resume(graph, REPLY)["back_translation"]) == 4  # subject + 3 sentences


def test_failed_translation_is_tried_once_more():
    def llm(schema, prompt):
        if schema is Translation and not fake.prompts[Translation]:
            fake.prompts[Translation].append(prompt)
            raise RuntimeError("token repeat limit reached")
        return fake(schema, prompt)
    fake = FakeLLM()
    graph, _ = start(llm)
    pairs = resume(graph, REPLY)["back_translation"]
    assert [pair["english"] for pair in pairs] == ["I am sending the documents."] * 2
    first, second = fake.prompts[Translation][:2]
    assert first != second and "Unterlagen" in second  # the same prompt would fail again


def test_translation_that_keeps_failing_is_shown_to_the_user():
    def llm(schema, prompt):
        if schema is Translation and "Ich sende" in prompt:
            raise RuntimeError("token repeat limit reached")
        return fake(schema, prompt)
    fake = FakeLLM()
    graph, _ = start(llm)
    pairs = resume(graph, REPLY)["back_translation"]
    assert graph.get_state(CONFIG).next == ("approve",)
    assert pairs[1] == {"german": "Ich sende die Unterlagen.", "english": TRANSLATION_FAILED}
    assert pairs[0]["english"] == "I am sending the documents."


def test_greeting_is_not_used_as_subject():
    def llm(schema, prompt):
        answer = fake(schema, prompt)
        return Draft(subject="Sehr geehrte Damen und Herren,", body=answer.body) if schema is Draft else answer
    fake = FakeLLM()
    graph, _ = start(llm)
    assert "Betreff: Ihr Schreiben\n" in resume(graph, REPLY)["reply"]


def test_user_can_stop_without_reply():
    graph, _ = start(FakeLLM())
    state = resume(graph, {"action": "done"})
    assert graph.get_state(CONFIG).next == () and "reply" not in state


def test_server_refuses_files_outside_its_folders():
    for folder, name in [("samples", "../README.txt"), ("C:/", "x.txt")]:
        with pytest.raises(RuntimeError):
            call_tools(("read_letter", {"folder": folder, "file_name": name}))
