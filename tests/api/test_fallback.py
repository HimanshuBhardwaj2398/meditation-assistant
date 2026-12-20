"""Keyword fallback: when Voyage is out of tokens or down, hybrid answers from keywords."""

import json
import threading
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from langchain_core.documents import Document

from api.main import create_app
from core.exceptions import SemanticUnavailableError
from core.limits import TokenBucket
from retrieval.embedding_cache import CachedQueryEmbeddings, QueryEmbeddingStore
from retrieval.query import RetrievalEngine
from retrieval.registry import default_retrievers


def test_cache_precedes_bucket_and_refills(database):
    now = [0.0]
    bucket = TokenBucket(1, clock=lambda: now[0])
    provider = Mock()
    provider.embed_query.return_value = [1.0]
    embed = CachedQueryEmbeddings(
        provider, QueryEmbeddingStore(database), model="test", bucket=bucket
    )
    assert embed.embed_query("first") == embed.embed_query("  first ")
    with pytest.raises(SemanticUnavailableError):
        embed.embed_query("second")
    assert provider.embed_query.call_count == 1
    now[0] += 60
    provider.embed_query.side_effect = RuntimeError("429 secret")
    with pytest.raises(SemanticUnavailableError):
        embed.embed_query("second")
    assert provider.embed_query.call_count == 2


def test_hybrid_degrades_even_if_empty_and_dense_returns_retry(database):
    engine = RetrievalEngine(db_url="sqlite://")
    store = Mock()
    engine._vector_store = store
    store.as_retriever.return_value.invoke.side_effect = SemanticUnavailableError()
    store.similarity_search_with_score.side_effect = SemanticUnavailableError()
    engine._fts_search = Mock(return_value=[Document(page_content="breath")])
    engine._enrich_with_document_info = Mock()
    with TestClient(create_app(database, default_retrievers(engine))) as client:
        query = {"question": "breath", "strategy": "hybrid"}
        hybrid = client.post("/v1/retrieve", json=query).json()
        assert hybrid["degraded"] and hybrid["items"][0]["text"] == "breath"
        assert client.post("/v1/playground", json=query).json()["runs"][0]["degraded"]
        engine._fts_search.return_value = []
        assert client.post("/v1/retrieve", json=query).json() == {
            "strategy": "hybrid",
            "items": [],
            "degraded": True,
        }
        store.as_retriever.return_value.invoke.side_effect = None
        store.as_retriever.return_value.invoke.return_value = []
        assert not client.post("/v1/retrieve", json=query).json()["degraded"]
        dense = client.post("/v1/retrieve", json={**query, "strategy": "similarity"})
        assert dense.status_code == 503 and int(dense.headers["retry-after"]) > 0


def keyword_only_engine(keyword_results, retry_after=7):
    """An engine whose Voyage half is out of tokens and whose keyword half returns these."""
    engine = RetrievalEngine(db_url="sqlite://")
    engine._vector_store = Mock()
    engine._vector_store.as_retriever.return_value.invoke.side_effect = SemanticUnavailableError(
        retry_after=retry_after
    )
    engine._fts_search = Mock(return_value=keyword_results)
    engine._enrich_with_document_info = Mock()
    return engine


def test_answer_is_busy_not_a_verdict_when_keywords_find_nothing(database):
    """With vectors unavailable, an empty keyword search says nothing about the texts."""
    service = Mock()
    engine = keyword_only_engine([])
    with TestClient(create_app(database, default_retrievers(engine), service)) as client:
        response = client.post("/v1/answer", json={"question": "first jhana?"})
    assert response.status_code == 503
    assert response.headers["retry-after"] == "7"
    assert "keyword" in response.json()["detail"]
    steps = response.json()["execution"]["steps"]
    assert [s["kind"] for s in steps if s["status"] == "fallback"] == ["retrieve", "semantic"]
    assert all(s["kind"] != "generate" for s in steps)
    service.answer.assert_not_called()


def test_degraded_search_is_logged(database, caplog):
    engine = keyword_only_engine([Document(page_content="breath")])
    with TestClient(create_app(database, default_retrievers(engine))) as client:
        with caplog.at_level("WARNING", logger="retrieval.query"):
            client.post("/v1/retrieve", json={"question": "breath", "strategy": "hybrid"})
    assert any("keyword" in r.getMessage() for r in caplog.records)


def test_busy_reply_waits_as_long_as_the_bucket_says(database):
    now = [0.0]
    bucket = TokenBucket(30, clock=lambda: now[0])
    for _ in range(30):
        assert bucket.retry_after() == 0
    provider = Mock()
    provider.embed_query.return_value = [1.0]
    embed = CachedQueryEmbeddings(
        provider, QueryEmbeddingStore(database), model="test", bucket=bucket
    )
    with pytest.raises(SemanticUnavailableError) as busy:
        embed.embed_query("new question")
    assert busy.value.retry_after == 2  # one token every 2 s at 30 a minute, not a fixed 60


def test_agent_reuses_the_api_engine(client):
    from api.routes.chat import get_agent_deps

    request = Mock(app=client.app)
    agent = get_agent_deps(request)
    assert agent.retrievers["hybrid"] is client.app.state.retrievers["hybrid"]


def test_chat_reports_a_fallback_made_in_a_worker_thread(client, monkeypatch):
    """The agent searches in a worker thread; the flag it raises must reach the reply."""
    from agent.nodes import AgentConfig, AgentDeps
    from agent.state import InterpretedQuery
    from api.routes.chat import get_agent_deps
    from retrieval.answering import GroundedAnswerService
    from retrieval.llm_client import LLMClient
    from retrieval.query import SearchResult, keyword_fallback
    from tests.agent.fakes import FakeInterpreter, FakeLLMClient, FakeTracer

    class FallingBackRetriever:
        name = "hybrid"

        def retrieve(self, query, k=5):
            assert threading.current_thread() is not threading.main_thread()
            keyword_fallback.get().retry_after = 2  # what hybrid search does on fallback
            return [SearchResult(text="Passage", document_id=1, chunk_uuid="u", chunk_index=0)]

    tracer = FakeTracer()
    model = LLMClient(model_id="test/mock", tracer=tracer)
    client.app.dependency_overrides[get_agent_deps] = lambda: AgentDeps(
        interpreter=FakeInterpreter(InterpretedQuery(queries=["q"])),
        grader_client=FakeLLMClient(['{"sufficient":true}']),
        direct_client=model,
        answer_service=GroundedAnswerService(llm_client=model, tracer=tracer),
        retrievers={"hybrid": FallingBackRetriever()},
        tracer=tracer,
        config=AgentConfig(max_rewrites=0),
    )
    reply = SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="A [1]"))])
    monkeypatch.setattr("litellm.completion", lambda **kw: iter([reply]))
    response = client.post("/v1/chat", json={"message": "q"})
    done = [json.loads(line) for line in response.iter_lines()][-1]
    assert done["type"] == "done" and done["degraded"] is True
