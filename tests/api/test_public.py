"""Exercise public limits and fallback without cloud credentials or network calls."""

from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from retrieval.embedding_cache import QueryEmbeddingStore


def answering_app(database, results, replies):
    """The real answer route over canned search results and a scripted model.

    The script raises when popped empty, so an unexpected model call fails the test.
    """
    from retrieval.answering import GroundedAnswerService
    from tests.agent.fakes import FakeLLMClient, FakeTracer
    from tests.api.test_retrieve import FakeRetriever

    llm = FakeLLMClient(list(replies))
    llm.model_id = "test/fake-model"
    service = GroundedAnswerService(llm_client=llm, tracer=FakeTracer())
    return create_app(database, {"hybrid": FakeRetriever("hybrid", results)}, service)


def passage():
    from tests.api.test_retrieve import _result

    return _result(1, "mn10", "Mindfulness Meditation", 0.03)


def test_limits_share_client_and_ignore_spoofed_ip(database, monkeypatch):
    monkeypatch.setenv("API_SEARCH_RPM", "1")
    fake = Mock(score_meaning=None)
    fake.retrieve.return_value = []
    with TestClient(create_app(database, {"hybrid": fake})) as client:
        assert client.post(
            "/v1/retrieve", json={"question": "one", "strategy": "hybrid"}
        ).is_success
        r = client.post(
            "/v1/retrieve",
            json={"question": "two", "strategy": "hybrid"},
            headers={"X-Forwarded-For": "203.0.113.1"},
        )
        assert r.status_code == 429 and int(r.headers["retry-after"]) > 0
        assert client.get("/v1/strategies").is_success  # reading has its own bucket


def test_no_llm_budget_leaves_browsing_and_retrieval(database, monkeypatch):
    monkeypatch.setenv("API_DAILY_LLM_LIMIT", "0")
    with TestClient(answering_app(database, [passage()], [])) as client:
        query = {"question": "a question", "strategy": "hybrid"}
        assert client.post("/v1/answer", json=query).status_code == 503
        assert client.post("/v1/chat", json={"message": "q"}).status_code == 503
        assert (
            client.post("/v1/playground", json={**query, "generate_answer": True}).status_code
            == 503
        )
        assert client.post("/v1/playground", json=query).is_success
        assert client.post("/v1/retrieve", json=query).is_success


def test_exact_origin_and_stats(database, corpus, monkeypatch):
    origin = "https://example.pages.dev"
    monkeypatch.setenv("API_WEB_ORIGIN", origin)
    with TestClient(create_app(database)) as client:
        for host in (origin, origin + ".invalid"):
            r = client.options(
                "/v1/chat",
                headers={
                    "Origin": host,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "content-type",
                },
            )
            assert (r.headers.get("access-control-allow-origin") == origin) == (host == origin)
        stats = client.get("/v1/stats").json()
        assert sum(stats["by_status"].values()) == 50
        assert len(stats["recent"]) == 5
        assert client.get("/tools").status_code == 404


@pytest.mark.parametrize("size,count", [(2001, 1), (1601, 5)])
def test_history_budget(client, size, count):
    history = [{"role": "user", "content": "x" * size}] * count
    assert client.post("/v1/chat", json={"message": "q", "history": history}).status_code == 422


def test_groq_only_blocks_paid_fallback(monkeypatch):
    from agent.router import client_for_role
    from retrieval.llm_client import LLMClient

    monkeypatch.setenv("LLM_GROQ_ONLY", "true")
    monkeypatch.setenv("LLM_ROLE_GRADER", "groq/openai/gpt-oss-20b")
    assert client_for_role("grader").fallback_models == []
    with pytest.raises(ValueError):
        LLMClient(model_id="openai/gpt-4o-mini")


def test_public_cache_omits_plaintext_and_bounds_growth(database):
    from db.schema import QueryEmbedding

    store = QueryEmbeddingStore(database, public_limit=1)
    for key in ("a", "b"):
        store.put(key, model="m", input_type="query", text="private question", embedding=[1.0])
    assert store.get("a") == [1.0]
    assert store.get("b") is None
    with database.session_scope() as session:
        assert session.get(QueryEmbedding, "a").text == ""


def test_daily_cutoff_is_shared_across_routes(monkeypatch, database):
    monkeypatch.setenv("API_DAILY_LLM_LIMIT", "1")
    with TestClient(answering_app(database, [passage()], ["An answer [1]."])) as client:
        assert client.post("/v1/answer", json={"question": "a question"}).is_success
        denied = client.post("/v1/chat", json={"message": "q"})
        assert denied.status_code == 503
        assert "Daily" in denied.json()["detail"]
        assert client.post("/v1/retrieve", json={"question": "q", "strategy": "hybrid"}).is_success


def test_a_turn_is_spent_only_when_the_model_runs(database, monkeypatch):
    from tests.api.test_retrieve import FakeRetriever

    monkeypatch.setenv("API_DAILY_LLM_LIMIT", "1")
    monkeypatch.setenv("API_CHAT_RPM", "100")  # test the daily cap, not the rate
    with TestClient(answering_app(database, [], ["An answer [1]."])) as client:
        for _ in range(2):  # nothing found: the route answers itself, no model call
            assert (
                client.post("/v1/answer", json={"question": "how is bread baked?"}).status_code
                == 200
            )
        client.app.state.retrievers["hybrid"] = FakeRetriever("hybrid", [passage()])
        assert client.post("/v1/answer", json={"question": "a question"}).status_code == 200
        assert client.post("/v1/answer", json={"question": "a question"}).status_code == 503


def test_answers_share_the_chat_rate_not_the_search_rate(database, monkeypatch):
    """An answer costs a model call, like a chat turn; a search costs none."""
    monkeypatch.setenv("API_CHAT_RPM", "1")
    with TestClient(answering_app(database, [], [])) as client:
        assert client.post("/v1/answer", json={"question": "a question"}).is_success
        assert client.post("/v1/answer", json={"question": "a question"}).status_code == 429
        assert client.post("/v1/chat", json={"message": "q"}).status_code == 429
        retrieve = client.post("/v1/retrieve", json={"question": "q", "strategy": "hybrid"})
        assert retrieve.is_success


def test_an_unexpected_error_keeps_its_cors_headers(database, monkeypatch, caplog):
    """Otherwise a browser reports a server bug as a CORS error."""
    origin = "https://example.pages.dev"
    monkeypatch.setenv("API_WEB_ORIGIN", origin)
    broken = Mock(score_meaning=None)
    broken.retrieve.side_effect = RuntimeError("internal detail")
    app = create_app(database, {"hybrid": broken})
    with TestClient(app, raise_server_exceptions=False) as client, caplog.at_level("ERROR"):
        response = client.post(
            "/v1/retrieve",
            json={"question": "q", "strategy": "hybrid"},
            headers={"Origin": origin},
        )
    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == origin
    assert response.json() == {"detail": "Something went wrong. Please try again."}
    assert any(r.exc_info and "internal detail" in str(r.exc_info[1]) for r in caplog.records)
