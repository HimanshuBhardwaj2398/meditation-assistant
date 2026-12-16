"""Offline coverage for the RAG playground. Real API and adapters, scripted engine."""

from unittest.mock import Mock

import pytest

from api.routes import playground
from db.schema import Document, DocumentStatus
from retrieval.answering import GroundedAnswerService
from retrieval.query import RetrievalStrategy, SearchResponse, SearchResult, SearchTrace
from retrieval.registry import default_retrievers
from tests.agent.fakes import FakeLLMClient, FakeRetriever, FakeTracer


@pytest.fixture
def engine(client):
    def search(question, *, strategy, k, fetch_k, score_threshold):
        items = [
            SearchResult(
                text="first",
                document_id=1,
                rank=1,
                score=0.0,
                metadata={"Header 1": "MN", "Header 2": "Mindfulness"},
            ),
            SearchResult(
                text="second",
                document_id=2,
                rank=2,
                chunk_index=0,
                chunk_uuid="uuid",
                metadata={"all_header_paths": ["DN > Sutta 1"]},
            ),
        ]
        if strategy == RetrievalStrategy.MMR:
            items = [SearchResult(text="alternative", document_id=2, rank=1)]
        trace = SearchTrace(
            "texts",
            "voyage",
            k,
            fetch_k,
            score_threshold,
            "start",
            12.3,
            len(items),
            langfuse_trace_id="trace-search-1",
            langfuse_trace_url="https://langfuse.local/trace/1",
        )
        return SearchResponse(question, strategy, items[:k], trace)

    engine = Mock()
    engine.search.side_effect = search
    client.app.state.retrievers = default_retrievers(engine)
    return engine


@pytest.fixture
def model(monkeypatch):
    model = FakeLLMClient(["A grounded reply [1]"])
    model.model_id = "local/mock"
    monkeypatch.setattr(
        playground,
        "GroundedAnswerService",
        lambda: GroundedAnswerService(llm_client=model, tracer=FakeTracer()),
    )
    return model


def run(client, **opts):
    response = client.post("/v1/playground", json={"strategy": "hybrid", "question": " q ", **opts})
    assert response.status_code == 200
    return response.json()


def test_compare_uses_identical_settings_and_preserves_the_trace(client, engine, model):
    data = run(client, strategy="threshold", compare_with="mmr", fetch_k=32, score_threshold=0.7)
    assert not model.calls
    assert data["answer"] is None
    assert [call.args for call in engine.search.call_args_list] == [("q",), ("q",)]
    first, second = data["runs"]
    assert [first["strategy"], second["strategy"]] == ["threshold", "mmr"]
    assert first["trace"]["score_threshold"] == 0.7
    assert second["trace"]["fetch_k"] == 32
    assert second["trace"]["langfuse_trace_id"] == "trace-search-1"
    assert first["items"][0]["headers"] == ["MN > Mindfulness"]
    assert first["items"][1]["headers"] == ["DN > Sutta 1"]
    assert second["items"][0]["result"]["score"] is None
    assert first["items"][0]["result"]["score"] == 0


def test_answer_only_uses_filtered_primary_and_preserves_ranks(client, engine, model):
    data = run(client, compare_with="mmr", document_ids=[2], generate_answer=True)
    primary = data["runs"][0]
    assert primary["retrieved_count"] == primary["trace"]["total_results"] == 2
    assert [item["result"]["rank"] for item in primary["items"]] == [2]
    assert len(model.calls) == 1
    prompt = data["answer"]["trace"]["user_prompt"]
    assert "second" in prompt and "first" not in prompt and "alternative" not in prompt
    [citation] = data["answer"]["citations"]
    assert citation["label"] == "[1]" and citation["chunk_uuid"] == "uuid"
    assert "langfuse_trace_url" in data["answer"]["trace"]


def test_empty_filter_skips_generation(client, engine, model):
    data = run(client, document_ids=[3], generate_answer=True)
    assert data["runs"][0]["items"] == []
    assert data["answer"] is None
    assert not model.calls


def test_failure_keeps_other_results_and_hides_provider_errors(client, engine, model):
    client.app.state.retrievers["broken"] = Mock()
    client.app.state.retrievers["broken"].retrieve.side_effect = RuntimeError("secret")
    model.responses = [RuntimeError("secret")]
    data = run(client, compare_with="broken", generate_answer=True)
    assert data["runs"][0]["items"]
    assert data["runs"][1]["error"]
    assert data["answer_error"]
    assert "secret" not in str(data)


def test_custom_registered_strategy_without_trace(client, engine):
    fake = FakeRetriever({"q": [SearchResult(text="custom", rank=1)]})
    client.app.state.retrievers["custom"] = fake
    [result] = run(client, strategy="custom", k=4)["runs"]
    assert result["trace"] is None and result["items"][0]["result"]["text"] == "custom"
    assert fake.calls == [("q", 4)]


@pytest.mark.parametrize(
    "opts",
    [
        {"question": "  "},
        {"strategy": "typo"},
        {"compare_with": "hybrid"},
        {"k": 13},
        {"compare_with": "mmr", "k": 12, "fetch_k": 6},
        {"score_threshold": 1.5},
    ],
)
def test_invalid_controls_do_not_run_retrieval(client, engine, opts):
    r = client.post("/v1/playground", json={"strategy": "hybrid", "question": "q", **opts})
    assert r.status_code == 422
    engine.search.assert_not_called()


def test_completed_document_lookup_survives_session_close(client, database, corpus):
    with database.session_scope() as session:
        session.add(Document(title="MN10 draft", status=DocumentStatus.PENDING))
    url = "/v1/playground/documents"
    expected = {"id": corpus["mn10_id"], "title": "MN10"}
    assert client.get(url, params={"q": "mn10"}).json()["items"] == [expected]
    assert expected in client.get(url, params={"q": str(expected["id"])}).json()["items"]
    assert client.get(url, params={"q": "%"}).json()["items"] == []
    assert len(client.get(url, params={"offset": 49}).json()["items"]) == 1
    assert client.get(url).json()["has_more"] is False
