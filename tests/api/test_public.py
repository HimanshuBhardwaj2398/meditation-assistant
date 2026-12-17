"""Exercise public limits and fallback without cloud credentials or network calls."""

from unittest.mock import Mock

from fastapi.testclient import TestClient

from api.main import create_app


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
        query = {"question": "q", "strategy": "hybrid"}
        assert client.post("/v1/answer", json=query).status_code == 503
        assert client.post("/v1/chat", json={"message": "q"}).status_code == 503
        assert (
            client.post("/v1/playground", json={**query, "generate_answer": True}).status_code
            == 503
        )
        assert client.post("/v1/playground", json=query).is_success
        assert client.post("/v1/retrieve", json=query).is_success


def test_daily_cutoff_is_shared_across_routes(monkeypatch, database):
    monkeypatch.setenv("API_DAILY_LLM_LIMIT", "1")
    with TestClient(answering_app(database, [passage()], ["An answer [1]."])) as client:
        assert client.post("/v1/answer", json={"question": "q"}).is_success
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
            assert client.post("/v1/answer", json={"question": "bread?"}).status_code == 200
        client.app.state.retrievers["hybrid"] = FakeRetriever("hybrid", [passage()])
        assert client.post("/v1/answer", json={"question": "q"}).status_code == 200
        assert client.post("/v1/answer", json={"question": "q"}).status_code == 503


def test_answers_share_the_chat_rate_not_the_search_rate(database, monkeypatch):
    """An answer costs a model call, like a chat turn; a search costs none."""
    monkeypatch.setenv("API_CHAT_RPM", "1")
    with TestClient(answering_app(database, [], [])) as client:
        assert client.post("/v1/answer", json={"question": "q"}).is_success
        assert client.post("/v1/answer", json={"question": "q"}).status_code == 429
        assert client.post("/v1/chat", json={"message": "q"}).status_code == 429
        retrieve = client.post("/v1/retrieve", json={"question": "q", "strategy": "hybrid"})
        assert retrieve.is_success
