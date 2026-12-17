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
    assert response.json() == {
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
