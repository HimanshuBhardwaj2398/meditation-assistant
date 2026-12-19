from retrieval.one_per_sutta import OnePerSuttaRetriever
from retrieval.query import SearchResult


class ListRetriever:
    name = "inner"
    score_meaning = "inner meaning"

    def __init__(self, results):
        self.results = results
        self.ks = []

    def retrieve(self, query, k=5):
        self.ks.append(k)
        return self.results[:k]


def chunk(uuid, doc, score=1.0):
    return SearchResult(text=uuid, chunk_uuid=uuid, document_id=doc, score=score, rank=0)


def test_keeps_the_best_chunk_of_each_sutta_and_renumbers():
    inner = ListRetriever(
        [chunk("a", 1), chunk("b", 1), chunk("c", 2), chunk("d", 3), chunk("e", 2)]
    )
    results = OnePerSuttaRetriever("one", inner).retrieve("q", k=2)
    assert [r.chunk_uuid for r in results] == ["a", "c"]
    assert [r.rank for r in results] == [1, 2]
    assert inner.ks == [6]  # over-fetches 3 x k


def test_returns_fewer_when_the_pool_runs_out():
    inner = ListRetriever([chunk("a", 1), chunk("b", 1)])
    assert [r.chunk_uuid for r in OnePerSuttaRetriever("one", inner).retrieve("q", k=5)] == ["a"]


def test_chunks_without_a_document_are_kept_by_uuid():
    inner = ListRetriever([chunk("a", None), chunk("b", None)])
    assert len(OnePerSuttaRetriever("one", inner).retrieve("q", k=5)) == 2


def test_says_what_its_score_means():
    retriever = OnePerSuttaRetriever("one", ListRetriever([]))
    assert "inner meaning" in retriever.score_meaning
    assert "one chunk per sutta" in retriever.score_meaning
