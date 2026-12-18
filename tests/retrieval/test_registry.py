"""Registry adapts RetrievalEngine strategies to the Retriever protocol."""

from retrieval.query import RetrievalStrategy, SearchResponse, SearchResult
from retrieval.registry import EngineRetriever, default_retrievers


class StubEngine:
    def __init__(self):
        self.calls = []

    def search(self, query, strategy, k=5, **kwargs):
        self.calls.append((query, strategy, k))
        results = [SearchResult(text="t", chunk_uuid="u1", document_id=1, rank=1)]
        return SearchResponse(query=query, strategy=strategy, results=results)


def test_engine_retriever_delegates_and_unwraps():
    engine = StubEngine()
    retriever = EngineRetriever("hybrid", engine, RetrievalStrategy.HYBRID)
    results = retriever.retrieve("what is mindfulness?", k=7)
    assert engine.calls == [("what is mindfulness?", RetrievalStrategy.HYBRID, 7)]
    assert [r.chunk_uuid for r in results] == ["u1"]
    assert retriever.name == "hybrid"


def test_default_retrievers_covers_all_strategies_sharing_one_engine():
    engine = StubEngine()
    retrievers = default_retrievers(engine=engine)
    assert set(retrievers) == {"similarity", "mmr", "threshold", "hybrid", "hybrid_one_per_sutta"}
    for r in retrievers.values():
        r.retrieve("q", k=2)
    assert len(engine.calls) == 5  # every arm went through the same engine
    assert engine.calls[-1][1] == RetrievalStrategy.HYBRID and engine.calls[-1][2] == 6


def test_sutta_map_is_registered_only_when_enabled():
    from config.settings import SuttaMapSettings

    off = default_retrievers(engine=StubEngine(), suttamap=SuttaMapSettings(enabled=False))
    on = default_retrievers(engine=StubEngine(), suttamap=SuttaMapSettings(enabled=True))
    assert "sutta_map" not in off
    sutta_map = on["sutta_map"]
    assert sutta_map.name == "sutta_map" and sutta_map.score_meaning
    # Registering connects to nothing: describe() reads settings only.
    assert sutta_map.describe()["channel_weights"]["guidance"] == 1.5


def test_the_environment_switches_sutta_map_on_without_code_changes(monkeypatch):
    # The API and the eval harness call default_retrievers() without a suttamap argument.
    assert "sutta_map" not in default_retrievers(engine=StubEngine())
    monkeypatch.setenv("SUTTAMAP_ENABLED", "true")
    assert "sutta_map" in default_retrievers(engine=StubEngine())
