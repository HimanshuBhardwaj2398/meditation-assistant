"""Registry of named retrieval strategies conforming to the Retriever port.

Consumed by the eval harness, the playground, and the retrieval API. New adapters register here.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Optional

from config.settings import SuttaMapSettings
from db.database import Database
from retrieval.base import Retriever
from retrieval.one_per_sutta import OnePerSuttaRetriever
from retrieval.query import RetrievalEngine, RetrievalStrategy, SearchResponse, SearchResult

# What SearchResult.score means for each strategy, for people reading results
# (GET /v1/strategies shows it). The scores are not comparable across strategies.
SCORE_MEANINGS: dict[RetrievalStrategy, str] = {
    RetrievalStrategy.SIMILARITY: "Cosine distance: lower is more relevant.",
    RetrievalStrategy.HYBRID: (
        "Fused rank score (weighted reciprocal rank fusion): higher is more relevant. "
        "Compare it only within one result list."
    ),
    RetrievalStrategy.MMR: "None: MMR returns no score. Use rank.",
    RetrievalStrategy.THRESHOLD: (
        "None: every result passed the similarity cut-off, and no score is returned. Use rank."
    ),
}


class EngineRetriever:
    """Adapts one RetrievalEngine strategy to the Retriever protocol."""

    def __init__(self, name: str, engine: RetrievalEngine, strategy: RetrievalStrategy):
        self.name = name
        self.score_meaning = SCORE_MEANINGS[strategy]
        self._engine = engine
        self._strategy = strategy

    def search_with_trace(
        self, query: str, *, k: int, fetch_k: int, score_threshold: float
    ) -> SearchResponse:
        """Expose engine controls to the playground without widening the Retriever port."""
        return self._engine.search(
            query, strategy=self._strategy, k=k, fetch_k=fetch_k, score_threshold=score_threshold
        )

    def retrieve(self, query: str, k: int = 5) -> list[SearchResult]:
        return self._engine.search(query, strategy=self._strategy, k=k).results


def default_retrievers(
    engine: Optional[RetrievalEngine] = None, suttamap: Optional[SuttaMapSettings] = None
) -> dict[str, Retriever]:
    """All registered strategies, sharing a single engine (one vector-store connection).

    sutta_map joins only when SUTTAMAP_ENABLED is set: it needs the map's tables and
    card vectors (python -m suttamap.build all) in the database first. sutta_cards and
    sutta_cards_v0 join when SUTTAMAP_CARDS_ENABLED is set: they also need the
    descriptions and their vectors (build descriptions, embed-descriptions). Registering it
    connects to nothing; its store and classifier are first used on the first question.
    """
    engine = engine or RetrievalEngine()
    retrievers: dict[str, Retriever] = {
        s.value: EngineRetriever(s.value, engine, s) for s in RetrievalStrategy
    }
    retrievers["hybrid_one_per_sutta"] = OnePerSuttaRetriever(
        "hybrid_one_per_sutta", retrievers["hybrid"]
    )
    suttamap = suttamap or SuttaMapSettings()
    if suttamap.enabled:
        from retrieval.sutta_map import build_sutta_map_retriever

        retrievers["sutta_map"] = build_sutta_map_retriever(engine, retrievers["hybrid"], suttamap)
    if suttamap.cards_enabled:
        from retrieval.sutta_map import build_sutta_cards_retriever

        for name, collection, table in (
            ("sutta_cards", suttamap.description_collection, "suttamap_descriptions"),
            ("sutta_cards_v0", suttamap.card_collection, "suttamap_cards"),
        ):
            retrievers[name] = build_sutta_cards_retriever(
                engine, retrievers["hybrid"], suttamap, name, collection, table
            )
    return retrievers


def question_strategy_registry(
    engine: RetrievalEngine,
    database: Database,
    base: dict[str, Retriever],
    settings: SuttaMapSettings,
) -> dict[str, Retriever]:
    """Extend API search without changing the evaluation baselines or explicit overrides."""
    from retrieval.sutta_lookup import SuttaLookup
    from retrieval.sutta_map import build_sutta_map_retriever
    from retrieval.three_part import ThreePartRetriever
    from suttamap.bundled import BundledMapStore

    registered = dict(base)
    registered["sutta_lookup"] = SuttaLookup(database)
    registered["three_part"] = ThreePartRetriever(base["hybrid"])
    if "enabled" not in settings.model_fields_set:
        registered["sutta_map"] = build_sutta_map_retriever(
            engine, base["hybrid"], settings, bundled=BundledMapStore(database)
        )
    return registered


def question_strategy(question: str, retrievers: Mapping[str, Retriever]) -> str | None:
    """Select an available specialized route, leaving ordinary search to the caller."""
    from retrieval.three_part import broad_question
    from suttamap.titles import references

    if "sutta_lookup" in retrievers and references(question):
        return "sutta_lookup"
    if "three_part" in retrievers and broad_question(question):
        return "three_part"
    return None
