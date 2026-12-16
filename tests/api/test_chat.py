"""Offline HTTP tests exercising the real agent graph and streaming adapter."""

import json
from types import SimpleNamespace

import pytest

from agent.nodes import AgentConfig, AgentDeps
from agent.state import AgentState, InterpretedQuery, SufficiencyGrade
from api.routes.chat import debug_summary, get_agent_deps
from retrieval.answering import GroundedAnswerService
from retrieval.llm_client import LLMClient
from retrieval.query import SearchResult
from tests.agent.fakes import FakeInterpreter, FakeLLMClient, FakeRetriever, FakeTracer


def test_debug_summary_extracts_loop_facts():
    state = AgentState(
        user_message="jhana?",
        interpreted=InterpretedQuery(intent="corpus_question", queries=["jhana factors"]),
        grade=SufficiencyGrade(sufficient=True),
        iterations=1,
        outcome="answer",
    )
    summary = debug_summary(state)
    assert summary["intent"] == "corpus_question"
    assert summary["queries"] == ["jhana factors"]
    assert summary["sufficient"] is True
    assert summary["iterations"] == 1
    assert summary["outcome"] == "answer"


def test_debug_summary_handles_empty_state():
    summary = debug_summary(AgentState(user_message="hi"))
    assert summary["intent"] is None
    assert summary["queries"] == []


@pytest.fixture
def deps(client):
    tracer = FakeTracer()
    model = LLMClient(model_id="test/mock", tracer=tracer)
    result = SearchResult(text="Passage", document_id=11, chunk_uuid="uuid", chunk_index=0)
    deps = AgentDeps(
        interpreter=FakeInterpreter(InterpretedQuery(queries=["q"])),
        grader_client=FakeLLMClient(['{"sufficient":true}']),
        direct_client=model,
        answer_service=GroundedAnswerService(llm_client=model, tracer=tracer),
        retrievers={"hybrid": FakeRetriever({"q": [result]})},
        tracer=tracer,
        config=AgentConfig(max_rewrites=0),
    )
    client.app.dependency_overrides[get_agent_deps] = lambda: deps
    return deps


def chunk(content):
    return SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=content))])


def read_events(response):
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-ndjson")
    return [json.loads(line) for line in response.iter_lines()]


def test_grounded_turn(client, deps, monkeypatch):
    def complete(**kwargs):
        assert kwargs["stream"]
        return iter([chunk(None), chunk("Jhāna"), chunk(" [1]"), SimpleNamespace(choices=[])])

    monkeypatch.setattr("litellm.completion", complete)
    history = [
        {"role": "user", "content": "Meditation?"},
        {"role": "assistant", "content": "Which practice?"},
    ]
    events = read_events(client.post("/v1/chat", json={"message": "  jhana? ", "history": history}))
    assert deps.interpreter.calls == [("jhana?", history)]
    assert events[:-1] == [{"type": "delta", "text": "Jhāna"}, {"type": "delta", "text": " [1]"}]
    done = events[-1]
    assert done["type"] == "done" and done["outcome"] == "answer"
    assert done["text"] == "Jhāna [1]"
    assert done["debug"]["chunks"] == 1
    assert done["citations"][0]["chunk_uuid"] == "uuid"
    assert done["citations"][0]["label"] == "[1]"
    assert deps.on_token is None


def test_clarification(client, deps):
    deps.grader_client = FakeLLMClient(
        ['{"sufficient":false, "clarifying_question":"Which text?"}']
    )
    [done] = read_events(client.post("/v1/chat", json={"message": "practice?"}))
    assert (done["type"], done["outcome"], done["text"]) == ("done", "clarify", "Which text?")
    assert done["citations"] == []


def test_direct_fallback_before_first_token(client, deps, monkeypatch):
    deps.interpreter = FakeInterpreter(InterpretedQuery(intent="other"))
    deps.direct_client.fallback_models = ["test/second"]

    def complete(model, **kwargs):
        if model == "test/mock":
            yield chunk("  ")
            raise RuntimeError("No answer")
        yield chunk("Hello")

    monkeypatch.setattr("litellm.completion", complete)
    delta, done = read_events(client.post("/v1/chat", json={"message": "Hi"}))
    assert delta["text"] == "Hello"
    assert done["outcome"] == "direct"
    assert not deps.retrievers["hybrid"].calls


def test_interrupted_answer_never_splices_in_a_fallback(client, deps, monkeypatch):
    deps.direct_client.fallback_models = ["test/second"]
    calls = []

    def complete(model, **kwargs):
        calls.append(model)
        yield chunk("Partial")
        raise RuntimeError("private provider details")

    monkeypatch.setattr("litellm.completion", complete)
    events = read_events(client.post("/v1/chat", json={"message": "practice?"}))
    assert events == [{"type": "delta", "text": "Partial"}, {"type": "error"}]
    assert calls == ["test/mock"]


@pytest.mark.parametrize(
    "payload",
    [
        {"message": "  "},
        {"message": "x" * 4001},
        {"message": "test", "history": [{"role": "system", "content": "forbidden"}]},
        {"message": "test", "history": [{"role": "user", "content": "query"}] * 7},
    ],
)
def test_invalid_request(client, deps, payload):
    assert client.post("/v1/chat", json=payload).status_code == 422
    assert not deps.interpreter.calls
