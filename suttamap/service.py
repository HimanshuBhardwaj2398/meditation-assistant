"""The sutta map's question-time core. Every door (retriever, agent step, tools, MCP) calls this.

find_suttas: classify needs, gather candidate suttas from five channels, fuse them
             with weighted reciprocal rank fusion, and keep why each sutta was chosen.
search:      find_suttas, then read inside: the best chunk of each chosen sutta, then
             hybrid chunks from suttas the map did not choose, so it never hides one.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field, replace
from typing import Any, Optional

from config.settings import SuttaMapSettings
from observability.execution import step
from retrieval.base import Retriever
from retrieval.query import SearchResult
from suttamap.classifier import Classification, NeedClassifier
from suttamap.curated import Need
from suttamap.store import SuttaMapStore

# Set once, before the first eval run; never tuned on the slice set. Forty rows would
# overfit any tuning: changing these needs its own dev split.
#
# With rrf_k = 60 a rank barely moves a score (1/61 vs 1/70), so weights act like votes.
# guidance is 1.5 (decided 2026-12-18, from intent, before any eval run): a sutta the map
# recommends, at any of its first ten ranks (>= 1.5/70 = 0.0214), beats a sutta two other
# channels agree on at their top ((0.6 + 0.5)/61 = 0.0180), but a sutta three other
# channels agree on ((0.6 + 0.5 + 0.5)/61 = 0.0262) still beats the map's first pick
# (1.5/61 = 0.0246). The map leads; strong outside agreement still counts.
CHANNEL_WEIGHTS = {
    "guidance": 1.5,
    "card_keyword": 0.5,
    "card_vector": 0.5,
    "chunk_hybrid": 0.6,
    "links": 0.3,
}
# The sutta_cards arm (round 2, decided 2026-12-18): search the sutta descriptions with no
# classifier, so no guidance and no links. Its weights are the map's own, frozen above, not
# chosen anew: nothing here was tuned on any eval row.
CARDS_WEIGHTS = {
    name: CHANNEL_WEIGHTS[name] for name in ("card_keyword", "card_vector", "chunk_hybrid")
}
RRF_K = 60
LINK_SEEDS = 5
_WORD = re.compile(r"[\w'’-]+")


@dataclass
class Why:
    channels: dict[str, int] = field(default_factory=dict)  # channel -> rank in that channel
    needs: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    roles: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)  # "parallel:mn10"


@dataclass
class SuttaHit:
    uid: str
    score: float
    why: Why


@dataclass
class MapSearch:
    hits: list[SuttaHit]
    classification: Classification
    query_vector: list[float]
    chunk_pool: list[SearchResult]


def _add(items: list[str], value: str) -> None:
    if value not in items:
        items.append(value)


def _unique(values: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(values))


def fuse(
    channels: dict[str, list[str]], weights: dict[str, float], rrf_k: int = RRF_K
) -> list[tuple[str, float]]:
    """Weighted reciprocal rank fusion: each sutta scores weight / (rrf_k + rank) per channel."""
    scores: dict[str, float] = defaultdict(float)
    for name, uids in channels.items():
        weight = weights.get(name, 1.0)
        for rank, uid in enumerate(_unique(uids), start=1):
            scores[uid] += weight / (rrf_k + rank)
    return sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))


class SuttaMapService:
    def __init__(
        self,
        store: SuttaMapStore,
        classifier_factory: Optional[Callable[[list[Need]], NeedClassifier]],
        embed_query: Callable[[str], list[float]],
        chunk_retriever: Retriever,
        settings: SuttaMapSettings,
        weights: Optional[dict[str, float]] = None,
    ):
        """classifier_factory None: no classifier, so no guidance and no links channel."""
        self._store = store
        self._classifier_factory = classifier_factory
        self._weights = weights if weights is not None else CHANNEL_WEIGHTS
        self._classifier: Optional[NeedClassifier] = None
        self._embed_query = embed_query
        self._chunks = chunk_retriever
        self._settings = settings

    def _classify(self, question: str) -> Classification:
        if self._classifier_factory is None:
            return Classification()
        if self._classifier is None:  # built on first use: construction stays offline
            self._classifier = self._classifier_factory(self._store.needs())
        return self._classifier.classify(question)

    def describe(self) -> dict[str, Any]:
        return {
            "classifier_model": (
                (self._settings.classifier_model or "LLM client default")
                if self._classifier_factory is not None
                else None
            ),
            "card_collection": self._card_collection(),
            "card_table": getattr(self._store, "card_table", "suttamap_cards"),
            "candidate_suttas": self._settings.candidate_suttas,
            "channel_depth": self._settings.channel_depth,
            "channel_weights": self._weights,
            "rrf_k": RRF_K,
            "link_seeds": LINK_SEEDS,
        }

    def _card_collection(self) -> str:
        described = getattr(self._store, "card_collection", None)
        return str(described) if described else self._settings.card_collection

    def find_suttas(self, question: str) -> MapSearch:
        with step("classify") as event:
            classification = self._classify(question)
            event.count = len(classification.needs)
            if classification.fell_back:
                event.status = "fallback"
        with step("embedding"):
            vector = self._embed_query(question)
        depth = self._settings.channel_depth
        why: dict[str, Why] = defaultdict(Why)
        channels: dict[str, list[str]] = {}

        if "guidance" in self._weights:
            with step("guidance") as event:
                guidance = self._store.guidance_for(classification.needs)
                channels["guidance"] = _unique(g.sutta_uid for g in guidance)
                event.count = len(channels["guidance"])
            for g in guidance:
                _add(why[g.sutta_uid].needs, g.need)
                _add(why[g.sutta_uid].sources, g.source_id)
                _add(why[g.sutta_uid].roles, g.role)

        if "card_vector" in self._weights:
            with step("card_vector") as event:
                channels["card_vector"] = self._store.card_vector_search(vector, depth)
                event.count = len(channels["card_vector"])
        # With a classifier, keywords are the needs' canonical terms; without one, the
        # question's own words, any of which may match (the descriptions carry everyday words).
        terms = classification.terms if self._classifier_factory else _WORD.findall(question)
        channels["card_keyword"] = []
        if terms:
            with step("titles") as event:
                channels["card_keyword"] = self._store.card_keyword_search(terms, depth)
                event.count = len(channels["card_keyword"])

        with step("map_hybrid") as event:
            chunk_pool = self._chunks.retrieve(question, k=depth)
            uid_of = self._store.uids_for_documents(
                [r.document_id for r in chunk_pool if r.document_id is not None]
            )
            # Keep the UID for hybrid passages that later fill empty map slots.
            chunk_pool = [
                replace(r, metadata={**r.metadata, "uid": uid_of[r.document_id]})
                if r.document_id is not None and r.document_id in uid_of
                else r
                for r in chunk_pool
            ]
            channels["chunk_hybrid"] = _unique(
                uid_of[r.document_id] for r in chunk_pool if r.document_id in uid_of
            )

            event.count = len(channels["chunk_hybrid"])
        if "links" in self._weights:
            with step("links"):
                self._add_links(channels, why)

        for name, uids in channels.items():
            for rank, uid in enumerate(uids, start=1):
                why[uid].channels.setdefault(name, rank)

        with step("map_fusion") as event:
            fused = fuse(channels, self._weights)[: self._settings.candidate_suttas]
            hits = [SuttaHit(uid, score, why[uid]) for uid, score in fused]
            event.count = len(hits)
        return MapSearch(hits, classification, vector, chunk_pool)

    def _add_links(self, channels: dict[str, list[str]], why: dict[str, Why]) -> None:
        """One hop along links, seeded by the best suttas of the channels so far."""
        seeds = [uid for uid, _ in fuse(channels, self._weights)[:LINK_SEEDS]]
        seed_rank = {uid: i for i, uid in enumerate(seeds)}

        def nearest_seed(link: Any) -> int:
            return min(
                seed_rank.get(link.src_uid, LINK_SEEDS), seed_rank.get(link.dst_uid, LINK_SEEDS)
            )

        neighbours: list[str] = []
        for link in sorted(self._store.linked(seeds), key=nearest_seed):
            if link.src_uid in seed_rank:
                seed, other = link.src_uid, link.dst_uid
            else:
                seed, other = link.dst_uid, link.src_uid
            if other in seed_rank:
                continue
            neighbours.append(other)
            _add(why[other].links, f"{link.kind}:{seed}")
        channels["links"] = _unique(neighbours)

    def search(self, question: str, k: int = 5) -> list[SearchResult]:
        found = self.find_suttas(question)
        with step("select_passages") as event:
            doc_of = self._store.documents_for([h.uid for h in found.hits])
            best = self._store.best_chunks(
                found.query_vector,
                [doc_of[h.uid] for h in found.hits if h.uid in doc_of],
                per_document=1,
            )
            by_doc = {r.document_id: r for r in best}

            results: list[SearchResult] = []
            for hit in found.hits:
                chunk = by_doc.get(doc_of.get(hit.uid))
                if chunk is None:
                    continue
                note = {"uid": hit.uid, **asdict(hit.why)}
                results.append(
                    replace(
                        chunk,
                        score=hit.score,
                        metadata={**chunk.metadata, "uid": hit.uid, "sutta_map": note},
                    )
                )
                if len(results) == k:
                    break

            event.count = len(results)
        matched = len(results)
        with step("backfill") as event:
            seen = {r.document_id for r in results}
            for chunk in found.chunk_pool:  # the map never hides a good chunk it does not know
                if len(results) == k:
                    break
                if chunk.document_id in seen:
                    continue
                seen.add(chunk.document_id)
                results.append(
                    replace(
                        chunk,
                        score=None,
                        metadata={**chunk.metadata, "sutta_map": {"fallback": True}},
                    )
                )
            event.count = len(results) - matched
            if event.count:
                event.status = "fallback"
        return [replace(r, rank=i) for i, r in enumerate(results, start=1)]
