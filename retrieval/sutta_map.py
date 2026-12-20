"""The sutta_map strategy: a thin Retriever adapter over suttamap.service.SuttaMapService."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Any

from config.settings import SuttaMapSettings
from retrieval.base import Retriever
from retrieval.query import SearchResult
from suttamap.titles import sutta_label

if TYPE_CHECKING:
    from suttamap.bundled import BundledMapStore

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
        for i, passage in enumerate(result):
            if uid := passage.metadata.get("uid"):
                result[i] = replace(
                    passage,
                    metadata={
                        **passage.metadata,
                        "sutta_label": sutta_label(uid, passage.source_title),
                    },
                )
        return result

    def describe(self) -> dict[str, Any]:
        described: dict[str, Any] = self._service.describe()
        return described


def build_sutta_map_retriever(
    engine: Any,
    hybrid: Retriever,
    settings: SuttaMapSettings,
    *,
    bundled: BundledMapStore | None = None,
) -> SuttaMapRetriever:
    """Wire the real pieces. Nothing connects until the first question."""
    from config.settings import VectorSettings
    from retrieval.llm_client import LLMClient
    from suttamap.classifier import NeedClassifier
    from suttamap.service import CHANNEL_WEIGHTS, SuttaMapService
    from suttamap.store import PgSuttaMapStore

    store = bundled or PgSuttaMapStore(settings.card_collection, VectorSettings().collection_name)
    weights = None
    if bundled:
        weights = {
            key: CHANNEL_WEIGHTS[key] for key in ("guidance", "card_keyword", "chunk_hybrid")
        }
    service = SuttaMapService(
        store=store,
        weights=weights,
        classifier_factory=lambda needs: NeedClassifier(
            LLMClient(model_id=settings.classifier_model), needs
        ),
        embed_query=lambda question: engine.embeddings.embed_query(question),
        chunk_retriever=hybrid,
        settings=settings,
    )
    return SuttaMapRetriever(service)


def build_sutta_cards_retriever(
    engine: Any,
    hybrid: Retriever,
    settings: SuttaMapSettings,
    name: str,
    card_collection: str,
    card_table: str,
) -> SuttaMapRetriever:
    """The map without a classifier: card vector, card keyword and chunk hybrid only.

    sutta_cards reads the descriptions (suttamap_descriptions, sutta_cards_v1);
    sutta_cards_v0, the ablation, reads the blurb cards (suttamap_cards, sutta_cards).
    """
    from config.settings import VectorSettings
    from suttamap.service import CARDS_WEIGHTS, SuttaMapService
    from suttamap.store import PgSuttaMapStore

    store = PgSuttaMapStore(
        card_collection, VectorSettings().collection_name, card_table=card_table
    )
    service = SuttaMapService(
        store=store,
        classifier_factory=None,
        embed_query=lambda question: engine.embeddings.embed_query(question),
        chunk_retriever=hybrid,
        settings=settings,
        weights=CARDS_WEIGHTS,
    )
    return SuttaMapRetriever(service, name=name)
