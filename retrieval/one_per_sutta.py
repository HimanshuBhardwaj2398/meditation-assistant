"""The control arm for the sutta map: a retriever that keeps one chunk per sutta.

The sutta map returns one chunk per sutta, so at sutta-level scoring it covers more
distinct suttas than plain hybrid does. This arm gives hybrid the same advantage. If
the map beats hybrid but not this arm, its edge was diversity, not the map.

Note: hybrid's candidate pool is tied to k (a known, parked issue), so asking the inner
retriever for 3 x k chunks also widens its pool. That is part of what this arm is.
"""

from __future__ import annotations

from dataclasses import replace

from retrieval.base import Retriever
from retrieval.query import SearchResult


class OnePerSuttaRetriever:
    def __init__(self, name: str, inner: Retriever, overfetch: int = 3):
        self.name = name
        inner_meaning = getattr(inner, "score_meaning", None) or "See the inner strategy."
        self.score_meaning = (
            f"{inner_meaning} Only the best chunk per sutta is kept, so ranks are renumbered "
            "(one chunk per sutta)."
        )
        self._inner = inner
        self._overfetch = overfetch

    def retrieve(self, query: str, k: int = 5) -> list[SearchResult]:
        kept: list[SearchResult] = []
        seen: set[object] = set()
        for result in self._inner.retrieve(query, k=k * self._overfetch):
            key = result.document_id if result.document_id is not None else result.chunk_uuid
            if key in seen:
                continue
            seen.add(key)
            kept.append(replace(result, rank=len(kept) + 1))
            if len(kept) == k:
                break
        return kept
