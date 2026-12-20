"""Real strategy registration and dispatch with offline corpus and provider doubles."""

from unittest.mock import Mock

import pytest
from sqlalchemy import select

from db.schema import Chunk
from retrieval.answering import GroundedAnswerService
from retrieval.query import SearchResult
from retrieval.sutta_lookup import select_passages
from retrieval.three_part import ThreePartRetriever
from suttamap.titles import references
from tests.agent.fakes import FakeLLMClient, FakeTracer
from tests.api.test_retrieve import FakeRetriever


@pytest.fixture
def named(client, corpus, database):
    with database.session_scope() as session:
        chunks = session.scalars(select(Chunk).order_by(Chunk.chunk_index))
        for chunk, header in zip(chunks, ["MN 10", "MN 10 > 1. Body", "MN 10 > 2. Feelings"]):
            chunk.chunk_metadata = {"all_header_paths": [header]}
    llm = FakeLLMClient(["From the text 【1†L4-L9】."])
    llm.model_id = "test/fake"
    client.app.state.answer_service = GroundedAnswerService(llm_client=llm, tracer=FakeTracer())
    client.app.state.retrievers["hybrid"] = FakeRetriever("hybrid", [])
    return llm


@pytest.fixture
def bundled_client(database, monkeypatch):
    from fastapi.testclient import TestClient

    from api.main import create_app

    monkeypatch.delenv("SUTTAMAP_ENABLED")
    with TestClient(create_app(database)) as client:
        yield client


def test_real_strategy_names_and_map_dispatch(bundled_client, monkeypatch):
    client = bundled_client
    names = {i["name"] for i in client.get("/v1/strategies").json()["items"]}
    assert {"hybrid", "sutta_lookup", "sutta_map", "three_part"} <= names
    retriever = client.app.state.retrievers["sutta_map"]
    search = Mock(
        return_value=[
            SearchResult(
                text="guided", rank=1, source_title="Nodding Off", metadata={"uid": "an7.61"}
            )
        ]
    )
    monkeypatch.setattr(retriever._service, "search", search)
    payload = {"question": "sleepy", "strategy": "sutta_map"}
    assert (
        client.post("/v1/playground", json=payload).json()["runs"][0]["items"][0]["result"]["text"]
        == "guided"
    )
    assert client.post("/v1/retrieve", json=payload).json()["items"][0]["text"] == "guided"
    assert client.app.state.limits.used == 2
    passage = retriever.retrieve("sleepy")[0]
    label = "AN 7.61 · Nodding Off · Pacalāyamānasutta"
    assert passage.metadata["sutta_label"] == label
    llm = FakeLLMClient(["Nodding Off [1]."])
    llm.model_id = "test/fake"
    answer = GroundedAnswerService(llm_client=llm, tracer=FakeTracer()).answer("sleepy", [passage])
    assert answer.citations[0].source_title == label
    assert label in answer.trace.user_prompt
    assert "Name the supporting discourses" in answer.trace.user_prompt


@pytest.mark.parametrize(
    "question, uid",
    [
        ("Satipaṭṭhānasutta", "mn10"),
        ("satipatthana sutta", "mn10"),
        ("Mahāsatipaṭṭhāna Sutta", "dn22"),
        ("Anapanasati Sutta", "mn118"),
        ("in MN 118", "mn118"),
        ("in SN 46.51", "sn46.51"),
        ("MN 10 (Satipatthana Sutta)", "mn10"),
    ],
)
def test_citation_spellings(question, uid):
    assert references(question) == {uid}


def test_ask_one_source_and_sections(client, named):
    body = client.post(
        "/v1/answer", json={"question": "What did Buddha teach in Satipatthana Sutta?"}
    ).json()
    assert [p["uid"] for p in body["citations"]] == ["mn10"] * 3
    assert body["answer"] == "From the text [1]."
    assert "MN10" in named.calls[0][1]["content"]
    for question in [
        "Summarise the second step of MN 10",
        "Satipatthana Sutta section 2",
        "Feelings in MN10",
    ]:
        data = client.post(
            "/v1/playground", json={"question": question, "strategy": "sutta_lookup"}
        ).json()
        assert [p["result"]["chunk_index"] for p in data["runs"][0]["items"]] == [2]
    assert not client.app.state.retrievers["hybrid"].calls


@pytest.mark.parametrize(
    "question", ["MN 9999", "Summarise step 30 of MN 10", "Metta Sutta", "Summarise step 2"]
)
def test_no_escape_to_other_texts(client, named, question):
    data = client.post("/v1/answer", json={"question": question}).json()
    assert data["passages"] == data["citations"] == []
    assert not named.calls and not client.app.state.retrievers["hybrid"].calls


def test_breathing_steps_require_a_complete_sequence():
    pairs = [
        f"‘I’ll breathe in instruction {i}.’ They practice like this: ‘I’ll breathe out instruction {i}.’"
        for i in range(1, 17)
    ]
    chunk = SearchResult(text=" ".join(pairs), chunk_uuid="original")
    [step] = select_passages([chunk], "mn118", "Step 16 of MN118")
    assert step.text == pairs[15] and step.chunk_uuid == "original"
    assert not select_passages([chunk], "mn118", "Step 17 of MN118")
    chunk.text = pairs[0]
    assert not select_passages([chunk], "mn118", "Step 1 of MN118")


def test_three_searches_share_context_and_citation_order(client, named):
    shared = SearchResult(text="shared", chunk_uuid="s")
    hybrid = Mock()
    hybrid.retrieve.side_effect = [
        [shared, SearchResult(text="more")],
        [shared, SearchResult(text="example")],
        [shared, SearchResult(text="definition")],
    ]
    client.app.state.retrievers["three_part"] = ThreePartRetriever(hybrid)
    body = client.post(
        "/v1/answer", json={"question": "Explain mindfulness with examples", "k": 3}
    ).json()
    steps = body["execution"]["steps"]
    assert [s["reason"] for s in steps if s["kind"] == "facet"] == [
        "practice",
        "examples",
        "concept",
    ]
    assert next(s["count"] for s in steps if s["kind"] == "merge") == 2
    assert len({call.args[0] for call in hybrid.retrieve.call_args_list}) == 3
    assert [c["excerpt"] for c in body["citations"]] == ["shared", "example", "definition"]
    assert [p["rank"] for p in body["passages"]] == [1, 2, 3]
    assert "Practice, Examples, and Concept" in named.calls[0][1]["content"]
    assert not shared.metadata


def test_overview_samples_main_headings_before_repeats():
    chunks = [
        SearchResult(text=h, metadata={"header_path": h})
        for h in [
            "Title",
            "Title > 1. Body > 1.1. Breath",
            "Title > 1. Body > 1.2. Postures",
            "Title > 2. Feelings",
        ]
    ]
    assert select_passages(chunks, "mn10", "Summarize MN 10") == [
        chunks[0],
        chunks[1],
        chunks[3],
        chunks[2],
    ]
    assert select_passages(chunks, "mn10", "section 1.2 of MN10") == [chunks[2]]
