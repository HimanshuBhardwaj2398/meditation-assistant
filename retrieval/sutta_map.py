"""The sutta_map strategy: a thin Retriever adapter over suttamap.service.SuttaMapService."""

from __future__ import annotations

from typing import Any

from config.settings import SuttaMapSettings
from retrieval.base import Retriever
from retrieval.query import SearchResult

SCORE_MEANING = (
    "Fused sutta score (weighted reciprocal rank fusion over the map's channels): higher is "
    "more relevant. Compare it only within one result list. Fallback rows have no score."
)


class SuttaMapRetriever:
    def __init__(self, service: Any, name: str = "sutta_map"):
        self.name = name
        self.score_meaning = SCORE_MEANING
        self._service = service

    def retrieve(self, query: str, k: int = 5) -> list[SearchResult]:
        result: list[SearchResult] = self._service.search(query, k=k)
        return result

    def describe(self) -> dict[str, Any]:
        described: dict[str, Any] = self._service.describe()
        return described


def build_sutta_map_retriever(
    engine: Any, hybrid: Retriever, settings: SuttaMapSettings
) -> SuttaMapRetriever:
    """Wire the real pieces. Nothing connects until the first question."""
    from config.settings import VectorSettings
    from retrieval.llm_client import LLMClient
    from suttamap.classifier import NeedClassifier
    from suttamap.service import SuttaMapService
    from suttamap.store import PgSuttaMapStore

    store = PgSuttaMapStore(settings.card_collection, VectorSettings().collection_name)
    service = SuttaMapService(
        store=store,
        classifier_factory=lambda needs: NeedClassifier(
            LLMClient(model_id=settings.classifier_model), needs
        ),
        embed_query=lambda question: engine.embeddings.embed_query(question),
        chunk_retriever=hybrid,
        settings=settings,
    )
    return SuttaMapRetriever(service)
