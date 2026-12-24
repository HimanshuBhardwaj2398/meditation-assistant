"""Ask answers small talk and one-word messages itself: no search, model call or daily turn."""

import json

import pytest

from retrieval.small_talk import MORE_DETAIL, REPLIES, needs_detail, small_talk
from tests.api.test_answer import MODEL_REPLY, _client, _llm
from tests.api.test_retrieve import FakeRetriever, _result


@pytest.mark.parametrize(
    ("message", "kind"),
    [
        ("hi", "greeting"),
        ("Hello!!", "greeting"),
        ("hi there", "greeting"),
        ("Good morning 🙂", "greeting"),
        ("how are you", "wellbeing"),
        ("hey, how are you?", "wellbeing"),
        ("how are you doimf", "wellbeing"),
        ("How’s it going?", "wellbeing"),
        ("thanks", "thanks"),
        ("thank you so much!", "thanks"),
        ("bye", "goodbye"),
        ("who are you?", "about"),
        ("hello, what can you do?", "about"),
    ],
)
def test_small_talk_is_recognised(message, kind):
    assert small_talk(message) == REPLIES[kind]


@pytest.mark.parametrize(
    "message",
    [
        "hi, what is mindfulness?",
        "hell",
        "what can I do",
        "who are they",
        "how are you reborn",
        "thanks to whom did Ananda awaken?",
        "help me",
    ],
)
def test_questions_are_not_small_talk(message):
    assert small_talk(message) is None


@pytest.mark.parametrize("message", ["hell", "mindfulness", "Mindfulness ?", "???", "asdf"])
def test_one_word_needs_detail(message):
    assert needs_detail(message)


@pytest.mark.parametrize(
    "message", ["MN10", "mn 10", "Satipatthanasutta", "right speech", "什么是正念"]
)
def test_specific_messages_do_not_need_detail(message):
    assert not needs_detail(message)


@pytest.mark.parametrize("strategy", ["auto", "hybrid", "sutta_lookup"])
@pytest.mark.parametrize("stream", [False, True])
def test_ask_replies_to_a_greeting_without_searching(database, strategy, stream):
    retrievers = {name: FakeRetriever(name, []) for name in ("hybrid", "sutta_lookup")}
    llm = _llm()
    with _client(database, retrievers, llm) as client:
        response = client.post(
            "/v1/answer",
            headers={"Accept": "application/x-ndjson" if stream else "application/json"},
            json={"question": "hi", "strategy": strategy},
        )
        assert client.app.state.limits.used == 0
    body = json.loads(response.text.splitlines()[-1])["answer"] if stream else response.json()
    assert body["answer"] == REPLIES["greeting"]
    assert body["citations"] == body["passages"] == []
    assert body["execution"]["outcome"] == "direct"
    assert body["execution"]["resolved"] is None
    assert [s["reason"] for s in body["execution"]["steps"]] == ["small_talk"]
    assert not llm.calls and not any(r.calls for r in retrievers.values())


def test_ask_requests_more_detail_for_one_word(database):
    hybrid = FakeRetriever("hybrid", [])
    with _client(database, {"hybrid": hybrid}, _llm()) as client:
        body = client.post("/v1/answer", json={"question": "mindfulness"}).json()
        assert client.app.state.limits.used == 0
    assert body["answer"] == MORE_DETAIL
    assert body["execution"]["outcome"] == "direct"
    assert body["execution"]["steps"][0]["reason"] == "one_word"
    assert not hybrid.calls


def test_a_greeting_before_a_question_still_searches(database):
    hybrid = FakeRetriever("hybrid", [_result(1, "mn10", "Mindfulness Meditation", 0.03)])
    with _client(database, {"hybrid": hybrid}, _llm(MODEL_REPLY)) as client:
        body = client.post("/v1/answer", json={"question": "hi, what is mindfulness?"}).json()
    assert body["answer"] == MODEL_REPLY
    assert len(hybrid.calls) == 1
