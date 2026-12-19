"""Step 3 of the retrieval API: the search engine is built once, when the app starts.

Each test swaps ``api.main.default_retrievers`` for a counter that hands back
fakes, so nothing here touches Voyage or Neon. ``with TestClient(app)`` runs the
app's lifespan: entering the block is startup, leaving it is shutdown.
"""

import pytest
from fastapi.testclient import TestClient

import api.main
from api.main import create_app
from retrieval.embedding_cache import QueryEmbeddingStore
from tests.api.test_retrieve import QUESTION, FakeRetriever, _result


@pytest.fixture
def build_count(monkeypatch) -> list[int]:
    """Counts calls to ``default_retrievers`` made through ``api.main``."""
    calls: list[int] = []

    def counting_default_retrievers(engine=None, *, suttamap=None):
        calls.append(1)
        return {"hybrid": FakeRetriever("hybrid", [_result(1, "mn10", "Mindfulness", 0.03)])}

    monkeypatch.setattr(api.main, "default_retrievers", counting_default_retrievers)
    return calls


def test_building_the_app_does_not_build_the_engine(database, build_count):
    # create_app's promise: importing or building the app never connects.
    create_app(database)
    assert build_count == []


def test_the_engine_is_built_once_at_startup_and_shared(database, build_count):
    with TestClient(create_app(database)) as client:
        assert len(build_count) == 1, "startup should build the retrievers, before any request"

        for _ in range(2):
            response = client.post(
                "/v1/retrieve", json={"question": QUESTION, "strategy": "hybrid", "k": 1}
            )
            assert response.status_code == 200

    assert len(build_count) == 1, "requests should reuse what startup built"


def test_injected_retrievers_win_over_the_real_ones(database, build_count):
    fakes = {"mmr": FakeRetriever("mmr", [_result(1, "mn20", "How to Stop Thinking", None)])}

    with TestClient(create_app(database, retrievers=fakes)) as client:
        response = client.post(
            "/v1/retrieve", json={"question": QUESTION, "strategy": "mmr", "k": 1}
        )

    assert response.status_code == 200
    assert fakes["mmr"].calls == [(QUESTION, 1)]
    assert build_count == [], "a test's fakes must not be replaced by the real engine"


def test_the_api_engine_caches_query_embeddings_in_the_apps_database(database, monkeypatch):
    # The cache is opt-in on the engine; the API is the caller that opts in.
    engines = []

    def capture(engine=None, *, suttamap=None):
        engines.append(engine)
        return {"hybrid": FakeRetriever("hybrid", [])}

    monkeypatch.setattr(api.main, "default_retrievers", capture)
    with TestClient(create_app(database)):
        pass

    (engine,) = engines
    assert isinstance(engine.query_cache, QueryEmbeddingStore)
    assert engine.query_cache._database is database


def test_prepared_database_exposes_description_search(database, monkeypatch):
    from retrieval.sutta_map import SuttaMapRetriever

    monkeypatch.delenv("SUTTAMAP_CARDS_ENABLED")
    monkeypatch.setattr(api.main, "description_index_ready", lambda db, collection: True)
    calls = []

    def retrieve(self, query, k=5):
        calls.append((self.describe()["card_table"], query, k))
        return [_result(1, "mn10", "Mindfulness", 0.03)]

    monkeypatch.setattr(SuttaMapRetriever, "retrieve", retrieve)
    with TestClient(create_app(database)) as client:
        items = client.get("/v1/strategies").json()["items"]
        names = {item["name"] for item in items}
        assert {"hybrid", "sutta_cards"} <= names
        assert not {"sutta_cards_v0", "sutta_map"} & names
        body = {"question": QUESTION, "strategy": "sutta_cards", "k": 1}
        response = client.post("/v1/retrieve", json=body)
        assert response.status_code == 200
        assert response.json()["items"][0]["uid"] == "mn10"
        assert response.json()["strategy"] == "sutta_cards"
        assert client.post("/v1/playground", json=body).status_code == 200
    assert calls == [("suttamap_descriptions", QUESTION, 1)] * 2


@pytest.mark.parametrize("enabled, ready", [("false", True), ("true", False)])
def test_disabled_or_incomplete_index_is_not_advertised(database, monkeypatch, enabled, ready):
    monkeypatch.setenv("SUTTAMAP_CARDS_ENABLED", enabled)
    monkeypatch.setattr(api.main, "description_index_ready", lambda db, collection: ready)
    with TestClient(create_app(database)) as client:
        names = {x["name"] for x in client.get("/v1/strategies").json()["items"]}
        assert "hybrid" in names and "sutta_cards" not in names
        response = client.post(
            "/v1/retrieve", json={"question": QUESTION, "strategy": "sutta_cards"}
        )
        assert response.status_code == 422
