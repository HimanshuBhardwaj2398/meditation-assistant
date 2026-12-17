"""Step 1 of the retrieval API: POST /v1/retrieve runs the strategy the client names.

The real strategies call Voyage and Neon, so these tests hand the app fake
retrievers through ``create_app(retrievers=...)``, keyed by the same names the
registry uses. A fake records every call, so a test can tell which one ran.

The tests fix only the JSON names the demo script needs: ``strategy`` and
``items``, and on each item ``rank``, ``uid``, ``title``, ``text`` and ``score``,
plus the two ids a client needs for its next move: ``chunk_uuid`` and
``document_id``.
"""

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from retrieval.query import RetrievalStrategy, SearchResult
from retrieval.registry import default_retrievers

QUESTION = "how do I deal with restlessness while meditating"


class FakeRetriever:
    """Stands in for one strategy: canned results, and a record of each call."""

    def __init__(self, name: str, results: list[SearchResult], score_meaning: str | None = None):
        self.name = name
        self.score_meaning = score_meaning
        self._results = results
        self.calls: list[tuple[str, int]] = []

    def retrieve(self, query: str, k: int = 5) -> list[SearchResult]:
        self.calls.append((query, k))
        return self._results[:k]


def _result(rank: int, uid: str, title: str, score: float | None) -> SearchResult:
    """One result shaped like the engine's: the sutta uid lives in the chunk metadata."""
    return SearchResult(
        text=f"A passage from {uid}.",
        score=score,
        chunk_uuid=f"{uid}-chunk-{rank}",
        document_id=rank,
        source_title=title,
        chunk_index=0,
        metadata={"uid": uid, "nikaya": "mn"},
        rank=rank,
    )


@pytest.fixture
def fakes() -> dict[str, FakeRetriever]:
    # Hybrid fills in a score; MMR leaves it None, as the real engine does.
    return {
        "hybrid": FakeRetriever(
            "hybrid",
            [
                _result(1, "mn10", "Mindfulness Meditation", 0.031),
                _result(2, "mn118", "Mindfulness of Breathing", 0.029),
                _result(3, "mn20", "How to Stop Thinking", 0.016),
            ],
        ),
        "mmr": FakeRetriever(
            "mmr",
            [
                _result(1, "mn20", "How to Stop Thinking", None),
                _result(2, "an6.55", "With Soṇa", None),
                _result(3, "mn10", "Mindfulness Meditation", None),
            ],
        ),
    }


@pytest.fixture
def retrieve_client(database, fakes) -> TestClient:
    with TestClient(create_app(database, retrievers=fakes)) as test_client:
        yield test_client


def test_the_named_strategy_runs_with_k(retrieve_client, fakes):
    response = retrieve_client.post(
        "/v1/retrieve", json={"question": QUESTION, "strategy": "mmr", "k": 2}
    )

    assert response.status_code == 200
    assert fakes["mmr"].calls == [(QUESTION, 2)]
    assert fakes["hybrid"].calls == [], "a strategy the client did not name ran"
    body = response.json()
    assert body["strategy"] == "mmr"
    assert len(body["items"]) == 2


def test_each_chunk_shows_its_rank_sutta_text_and_score(retrieve_client):
    response = retrieve_client.post(
        "/v1/retrieve", json={"question": QUESTION, "strategy": "hybrid", "k": 3}
    )

    assert response.status_code == 200
    items = response.json()["items"]
    assert [item["rank"] for item in items] == [1, 2, 3], "not best first"
    first = items[0]
    assert first["uid"] == "mn10"
    assert first["title"] == "Mindfulness Meditation"
    assert first["text"] == "A passage from mn10."
    assert first["score"] == pytest.approx(0.031)


def test_a_strategy_without_scores_returns_null_not_zero(retrieve_client):
    response = retrieve_client.post(
        "/v1/retrieve", json={"question": QUESTION, "strategy": "mmr", "k": 3}
    )

    assert response.status_code == 200
    # 0.0 would claim "scored, and scored worst"; null says "this method has no score".
    assert [item["score"] for item in response.json()["items"]] == [None, None, None]


def test_each_chunk_carries_the_ids_for_the_next_request(retrieve_client):
    response = retrieve_client.post(
        "/v1/retrieve", json={"question": QUESTION, "strategy": "hybrid", "k": 3}
    )

    assert response.status_code == 200
    first = response.json()["items"][0]
    # chunk_uuid names this one chunk (the eval scores against it);
    # document_id is what GET /v1/documents/{id} takes, to open the sutta.
    assert first["chunk_uuid"] == "mn10-chunk-1"
    assert first["document_id"] == 1


def test_a_chunk_missing_its_document_id_still_comes_back(database):
    # The engine's document lookup only logs a warning when it fails, so a
    # result can arrive without a document_id. The API sends null, not a 500.
    orphan = _result(1, "mn10", "Mindfulness Meditation", None)
    orphan.document_id = None
    retrievers = {"mmr": FakeRetriever("mmr", [orphan])}

    with TestClient(create_app(database, retrievers=retrievers)) as client:
        response = client.post("/v1/retrieve", json={"question": QUESTION, "strategy": "mmr"})

    assert response.status_code == 200
    assert response.json()["items"][0]["document_id"] is None


def _prefilled_body(openapi: dict) -> dict:
    """The body "Try it out" starts with, whichever way the example is declared.

    Looks where /docs looks: an example on the request body, then on the model,
    then one per field. A field with no example would show up as "string".
    """
    content = openapi["paths"]["/v1/retrieve"]["post"]["requestBody"]["content"]["application/json"]
    if "example" in content:
        return content["example"]
    if content.get("examples"):
        return next(iter(content["examples"].values()))["value"]
    schema = content["schema"]
    if schema.get("examples"):
        return schema["examples"][0]
    ref = next(part["$ref"] for part in [schema, *schema.get("allOf", [])] if "$ref" in part)
    model = openapi["components"]["schemas"][ref.rsplit("/", 1)[-1]]
    if model.get("examples"):
        return model["examples"][0]
    return {
        name: field["examples"][0] if field.get("examples") else field.get("default", "string")
        for name, field in model["properties"].items()
    }


def test_try_it_out_starts_with_a_request_that_works(database):
    # Every registered name gets a fake, so any real strategy name works.
    retrievers = {
        s.value: FakeRetriever(s.value, [_result(1, "mn10", "Mindfulness Meditation", None)])
        for s in RetrievalStrategy
    }
    with TestClient(create_app(database, retrievers=retrievers)) as client:
        openapi = client.get("/openapi.json").json()
        body = _prefilled_body(openapi)
        response = client.post("/v1/retrieve", json=body)

    assert response.status_code == 200, f"/docs pre-fills {body}, which fails: {response.text}"
    fields = openapi["components"]["schemas"]["RetrieveRequest"]["properties"]
    undescribed = [name for name, field in fields.items() if not field.get("description")]
    assert not undescribed, f"/docs shows no description for {undescribed}"


def test_docs_show_the_request_and_response_shapes(retrieve_client):
    route = retrieve_client.get("/openapi.json").json()["paths"]["/v1/retrieve"]["post"]

    assert "requestBody" in route, "/docs would show no body to fill in"
    response_schema = route["responses"]["200"]["content"]["application/json"]["schema"]
    assert "$ref" in response_schema, "/docs would show no response model"


# Step 2: an error contract a client can act on. Every 422 has FastAPI's own
# shape: "detail" is a list of errors, each naming the field it is about ("loc"),
# what kind of error it is ("type") and what went wrong ("msg").


def _error_about(response, field: str) -> dict:
    """The one error entry about ``field`` in a 422 body."""
    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    assert isinstance(detail, list), f"detail is not a list of errors: {detail!r}"
    about = [error for error in detail if error.get("loc") == ["body", field]]
    assert len(about) == 1, f"expected one error about {field!r}, got {detail!r}"
    error = about[0]
    assert error.get("type") and error.get("msg"), f"error lacks type or msg: {error!r}"
    return error


def test_a_misspelled_strategy_gets_an_error_naming_the_valid_ones(retrieve_client, fakes):
    response = retrieve_client.post(
        "/v1/retrieve", json={"question": QUESTION, "strategy": "hybird", "k": 3}
    )

    error = _error_about(response, "strategy")
    missing = [name for name in fakes if name not in error["msg"]]
    assert not missing, f"the error does not name {missing}: {error['msg']!r}"
    assert all(not fake.calls for fake in fakes.values()), "a strategy ran on a bad request"


def test_k_zero_gets_an_error_stating_the_allowed_range(retrieve_client):
    response = retrieve_client.post(
        "/v1/retrieve", json={"question": QUESTION, "strategy": "mmr", "k": 0}
    )

    assert "greater than 0" in _error_about(response, "k")["msg"]


def test_a_strategy_added_to_the_registry_is_accepted_and_named(database):
    # Phase 4 adds "hybrid+rerank" as an entry in the retriever dict, not as a
    # RetrievalStrategy value. The API must take it with no change of its own.
    reranked = FakeRetriever("hybrid+rerank", [_result(1, "mn21", "The Simile of the Saw", 0.9)])
    retrievers = {"hybrid": FakeRetriever("hybrid", []), "hybrid+rerank": reranked}

    with TestClient(create_app(database, retrievers=retrievers)) as client:
        accepted = client.post(
            "/v1/retrieve", json={"question": QUESTION, "strategy": "hybrid+rerank"}
        )
        misspelled = client.post(
            "/v1/retrieve", json={"question": QUESTION, "strategy": "hybrid+rernak"}
        )

    assert accepted.status_code == 200, accepted.text
    assert reranked.calls == [(QUESTION, 5)]
    assert "hybrid+rerank" in _error_about(misspelled, "strategy")["msg"]


def test_strategies_lists_each_name_and_what_its_score_means(database):
    retrievers = {
        "mmr": FakeRetriever("mmr", [], score_meaning="None: use rank."),
        "hybrid": FakeRetriever("hybrid", [], score_meaning="Higher is more relevant."),
        "unexplained": FakeRetriever("unexplained", []),
    }

    with TestClient(create_app(database, retrievers=retrievers)) as client:
        response = client.get("/v1/strategies")

    assert response.status_code == 200
    assert response.json()["items"] == [
        {"name": "hybrid", "score_meaning": "Higher is more relevant."},
        {"name": "mmr", "score_meaning": "None: use rank."},
        {"name": "unexplained", "score_meaning": None},
    ]


def test_every_registered_strategy_says_what_its_score_means():
    # EngineRetriever only stores the engine, so no connection is made here.
    retrievers = default_retrievers(engine=object())  # type: ignore[arg-type]

    assert set(retrievers) == {s.value for s in RetrievalStrategy} | {"hybrid_one_per_sutta"}
    assert all(retriever.score_meaning for retriever in retrievers.values())
