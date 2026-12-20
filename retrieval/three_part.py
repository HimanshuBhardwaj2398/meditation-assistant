"""Complementary hybrid searches with one shared passage and citation budget."""

import re
from dataclasses import replace

from observability.execution import step
from retrieval.base import Retriever
from retrieval.query import SearchResult

FACETS = {
    "Practice": "how to practice",
    "Examples": "a simile illustrating",
    "Concept": "what is meant by",
}


def broad_question(question: str) -> bool:
    """Conservative automatic routing for Ask. The playground can force all three."""
    q = question.casefold()
    if re.search(r"\b(only|just|briefly|step|section|summari[sz]e|quote|list|who|when|where)\b", q):
        return False
    angles = (
        r"\b(practi[cs]e|practical|apply|how (do|can|to)|cultivate)\b",
        r"\b(examples?|illustrate|similes?)\b",
        r"\b(concepts?|theory|meaning|what (is|are)|understand|explain)\b",
    )
    return sum(bool(re.search(pattern, q)) for pattern in angles) >= 2 or bool(
        re.match(
            r"(?:please )?(?:explain|teach me about|help me understand|tell me about|give me an overview of)\b",
            q,
        )
    )


class ThreePartRetriever:
    name = "three_part"
    score_meaning = (
        "Practice, examples and concept results alternate by rank. Repeated passages appear once."
    )

    def __init__(self, hybrid: Retriever):
        self.hybrid = hybrid

    def retrieve(self, query: str, k: int = 5) -> list[SearchResult]:
        # Short topic requests also work with the hybrid engine's all-words keyword search.
        topic = re.sub(
            r"^(?:please )?(?:explain|teach me about|help me understand|tell me about|give me an overview of)\s+",
            "",
            query,
            flags=re.I,
        )
        topic = re.split(
            r"\s+(?:with|including)\s+(?:an? |practical |practice )?(?:examples?|instructions|similes?)\b",
            topic,
            maxsplit=1,
            flags=re.I,
        )[0]
        pools = {}
        for facet, focus in FACETS.items():
            with step("facet") as event:
                event.reason = facet.lower()
                matches = self.hybrid.retrieve(f"{focus} {topic}", k=k)
                event.count = len(matches)
                pools[facet] = iter(matches)
        skipped = 0
        with step("merge") as event:
            results: list[SearchResult] = []
            seen = set()
            # Each angle contributes its highest remaining *distinct* passage per round.
            while len(results) < k:
                before = len(results)
                for facet, pool in pools.items():
                    for item in pool:
                        key = item.chunk_uuid or (item.document_id, item.chunk_index, item.text)
                        if key in seen:
                            skipped += 1
                            continue
                        seen.add(key)
                        results.append(
                            replace(
                                item,
                                rank=len(results) + 1,
                                score=None,
                                metadata={**item.metadata, "search_facet": facet},
                            )
                        )
                        break
                    if len(results) == k:
                        break
                if len(results) == before:
                    break
            event.count = skipped
        return results
