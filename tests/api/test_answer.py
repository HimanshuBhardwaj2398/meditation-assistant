"""POST /v1/answer: a question in, a grounded answer with citations out.

The route is thin. It searches with hybrid, hands the passages to
``GroundedAnswerService`` and shapes the reply. So these tests inject both halves:
fake retrievers (as in test_retrieve.py) and the real answer service wrapped around
a scripted LLM client. Nothing here calls Voyage, Neon or a model provider.

What the tests pin down is the contract a client relies on: ``answer``,
``citations`` (what the model was shown, each traceable to a chunk), ``passages``
(what search found, best first) and ``degraded`` (always false until the Voyage
gate exists).
"""

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from api.routes.answer import NOT_COVERED
from retrieval.answering import GroundedAnswerService
from tests.agent.fakes import FakeLLMClient, FakeTracer
from tests.api.test_retrieve import QUESTION, FakeRetriever, _result

MODEL_REPLY = "Notice the restlessness, then return to the breath [1][2]."


def _llm(*replies) -> FakeLLMClient:
    """A scripted model. Popping from an empty script raises, so an unexpected call fails."""
    llm = FakeLLMClient(list(replies))
    llm.model_id = "test/fake-model"
    return llm


def _client(database, retrievers, llm) -> TestClient:
    service = GroundedAnswerService(llm_client=llm, tracer=FakeTracer())
    return TestClient(create_app(database, retrievers=retrievers, answer_service=service))


@pytest.fixture
def fakes() -> dict[str, FakeRetriever]:
    return {
        "hybrid": FakeRetriever(
            "hybrid",
            [
                _result(1, "mn10", "Mindfulness Meditation", 0.031),
                _result(2, "mn118", "Mindfulness of Breathing", 0.029),
                _result(3, "mn20", "How to Stop Thinking", 0.016),
            ],
        ),
        "mmr": FakeRetriever("mmr", [_result(1, "mn20", "How to Stop Thinking", None)]),
    }


def test_an_answer_comes_back_with_citations_a_reader_can_check(database, fakes):
    llm = _llm(MODEL_REPLY)
    with _client(database, fakes, llm) as client:
        response = client.post("/v1/answer", json={"question": QUESTION})

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == MODEL_REPLY
    assert body["degraded"] is False
    # Citations are what the model saw, numbered as it saw them ([1] in the answer is
    # number 1), each traceable to a chunk. A number, not "[1]": formatting is the client's.
    assert [c["number"] for c in body["citations"]] == [1, 2, 3]
    assert [c["uid"] for c in body["citations"]] == ["mn10", "mn118", "mn20"]
    assert body["citations"][0]["chunk_uuid"] == "mn10-chunk-1"
    assert body["citations"][0]["excerpt"].startswith("A passage from mn10")
    # Passages are what search found, best first, in the same shape /v1/retrieve uses.
    assert [p["rank"] for p in body["passages"]] == [1, 2, 3]


def test_it_always_searches_with_hybrid_and_the_requested_k(database, fakes):
    with _client(database, fakes, _llm(MODEL_REPLY)) as client:
        client.post("/v1/answer", json={"question": QUESTION, "k": 2})

    assert fakes["hybrid"].calls == [(QUESTION, 2)]
    assert fakes["mmr"].calls == []


def test_when_search_finds_nothing_it_says_so_without_calling_the_model(database):
    empty = {"hybrid": FakeRetriever("hybrid", [])}
    llm = _llm()  # an empty script: any model call would raise
    with _client(database, empty, llm) as client:
        response = client.post("/v1/answer", json={"question": "how do I bake sourdough?"})

    assert response.status_code == 200
    body = response.json()
    assert body.pop("execution")["outcome"] == "empty"
    assert body == {
        "question": "how do I bake sourdough?",
        "answer": NOT_COVERED,
        "citations": [],
        "passages": [],
        "degraded": False,
    }
    assert llm.calls == []


def test_when_the_model_fails_the_client_gets_503_without_provider_details(database, fakes):
    llm = _llm(RuntimeError("groq: rate limit for key gsk_secret"))
    with _client(database, fakes, llm) as client:
        response = client.post("/v1/answer", json={"question": QUESTION})

    assert response.status_code == 503
    assert "groq" not in response.text
    assert "gsk_secret" not in response.text


def test_the_response_never_exposes_the_prompt(database, fakes):
    with _client(database, fakes, _llm(MODEL_REPLY)) as client:
        response = client.post("/v1/answer", json={"question": QUESTION})

    assert "prompt" not in response.text
    assert "trace" not in response.json()


@pytest.mark.parametrize(
    "payload",
    [
        {"question": "   "},
        {"question": "x" * 1001},
        {"question": QUESTION, "k": 0},
        {"question": QUESTION, "k": 11},
    ],
    ids=["blank", "too-long", "k-zero", "k-too-big"],
)
def test_a_question_outside_the_limits_is_rejected_before_any_search(database, fakes, payload):
    with _client(database, fakes, _llm()) as client:
        response = client.post("/v1/answer", json=payload)

    assert response.status_code == 422
    assert fakes["hybrid"].calls == []


def test_ask_capabilities_and_overrides(database, fakes, monkeypatch):
    monkeypatch.setenv("API_CHAT_RPM", "10")
    fakes["sutta_map"] = FakeRetriever("sutta_map", [_result(1, "mn10", "Title", 0.4)])
    with _client(database, fakes, _llm("See [1].")) as client:
        capabilities = client.get("/v1/strategies").json()
        assert capabilities["ask_methods"] == ["hybrid", "sutta_map"]
        assert capabilities["ask_stream"]
        for method in ["mmr", "three_part", "unknown"]:
            assert (
                client.post(
                    "/v1/answer", json={"question": QUESTION, "strategy": method}
                ).status_code
                == 422
            )
        payload = {"question": QUESTION, "strategy": "sutta_map"}
        first = client.post("/v1/answer", json=payload).json()
        assert first["execution"]["resolved"] == "sutta_map"
        assert first["execution"]["steps"][0]["reason"] == "user_selected"
        assert client.app.state.limits.used == 1
        client.app.state.limits.used = client.app.state.limits.settings.daily_llm_limit
        limited = client.post("/v1/answer", json=payload)
        assert limited.status_code == 503
        assert limited.json()["execution"]["outcome"] == "limited"
        assert len(fakes["sutta_map"].calls) == 1
        assert not fakes["hybrid"].calls


def test_empty_map_still_charges_classifier(database):
    with _client(database, {"sutta_map": FakeRetriever("sutta_map", [])}, _llm()) as client:
        reply = client.post("/v1/answer", json={"question": QUESTION, "strategy": "sutta_map"})
        assert reply.json()["execution"]["outcome"] == "empty"
        assert client.app.state.limits.used == 1


def test_stream_steps_match_completed_answer(database, fakes):
    import json

    with _client(database, fakes, _llm("[2] [2] [1](https://example.org) [03] [99]")) as client:
        response = client.post(
            "/v1/answer", headers={"Accept": "application/x-ndjson"}, json={"question": QUESTION}
        )
    events = [json.loads(line) for line in response.iter_lines()]
    assert events[-1]["type"] == "done"
    run = events[-1]["answer"]["execution"]
    assert run["requested"] == "auto" and run["resolved"] == "hybrid"
    assert run["cited"] == [2]
    assert [s["kind"] for s in run["steps"]] == [
        "route",
        "retrieve",
        "context",
        "generate",
        "citations",
    ]
    assert [s["count"] for s in run["steps"]] == [None, 3, 3, None, 1]
    for step in run["steps"]:
        start, end = [e["step"] for e in events[:-1] if e["step"]["id"] == step["id"]]
        assert start["status"] == "started"
        assert end == step
    assert QUESTION not in json.dumps(events[:-1])


def test_stream_error_preserves_steps_without_provider_text(database, fakes):
    import json

    with _client(database, fakes, _llm(RuntimeError("private-sentinel"))) as client:
        response = client.post(
            "/v1/answer", headers={"Accept": "application/x-ndjson"}, json={"question": QUESTION}
        )
    last = json.loads(response.text.splitlines()[-1])
    assert last["type"] == "error" and last["status"] == 503
    assert last["execution"]["steps"][-1]["status"] == "failed"
    assert "private-sentinel" not in response.text


def test_specific_sutta_requires_one_reference(database):
    retriever = FakeRetriever("sutta_lookup", [])
    with _client(database, {"sutta_lookup": retriever}, _llm()) as client:
        for q in ("breathing", "MN 10 and MN 118"):
            run = client.post(
                "/v1/answer", json={"question": q, "strategy": "sutta_lookup"}
            ).json()["execution"]
            assert run["resolved"] is None and run["outcome"] == "clarification"
            assert len(run["steps"]) == 1
        assert not retriever.calls and client.app.state.limits.used == 0
