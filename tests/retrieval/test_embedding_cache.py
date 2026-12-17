"""Step 2 of the public query API: query vectors are cached in a database table.

``CachedQueryEmbeddings`` wraps the real Voyage embedder and has the same methods, so
PGVector cannot tell the difference. A fake embedder stands in for Voyage and counts
its calls; the store runs on a throwaway SQLite file through the real ``db.schema``.
"""

import pytest
from langchain_core.embeddings import Embeddings

from config.settings import DatabaseSettings
from db.database import Database
from db.schema import Base, QueryEmbedding
from retrieval.embedding_cache import (
    CachedQueryEmbeddings,
    QueryEmbeddingStore,
    cache_key,
    normalize,
)
from retrieval.query import RetrievalEngine
from tests import sqlite_compat

sqlite_compat.install()

MODEL = "voyage-3.5"


class FakeEmbedder(Embeddings):
    """Stands in for Voyage: a vector derived from the text, and a log of every call."""

    def __init__(self):
        self.queries: list[str] = []
        self.documents: list[list[str]] = []

    def embed_query(self, text: str) -> list[float]:
        self.queries.append(text)
        return [float(len(text)), 0.5, -0.25]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.documents.append(list(texts))
        return [[1.0, 2.0, 3.0] for _ in texts]


@pytest.fixture
def database(tmp_path) -> Database:
    db = Database(DatabaseSettings(url=f"sqlite:///{tmp_path / 'cache.db'}"))
    Base.metadata.create_all(db.engine)
    return db


@pytest.fixture
def voyage() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture
def cached(database, voyage) -> CachedQueryEmbeddings:
    return CachedQueryEmbeddings(voyage, QueryEmbeddingStore(database), model=MODEL)


def _rows(database) -> list[QueryEmbedding]:
    with database.session_scope() as session:
        rows = session.query(QueryEmbedding).all()
        session.expunge_all()
        return rows


def test_the_second_ask_of_a_question_skips_voyage(cached, voyage):
    first = cached.embed_query("What is the simile of the saw?")
    second = cached.embed_query("What is the simile of the saw?")

    assert second == first
    assert voyage.queries == ["What is the simile of the saw?"]


def test_spacing_differences_share_one_entry_and_voyage_sees_the_tidied_text(cached, voyage):
    cached.embed_query("  What is   the simile\nof the saw? ")
    cached.embed_query("What is the simile of the saw?")

    # The key describes exactly what was embedded: the tidied text, not the raw one.
    assert voyage.queries == ["What is the simile of the saw?"]


def test_case_is_kept_because_it_can_change_meaning(cached, voyage):
    cached.embed_query("Right View")
    cached.embed_query("right view")

    assert voyage.queries == ["Right View", "right view"]


def test_a_different_model_never_reuses_another_models_vector(database, voyage):
    store = QueryEmbeddingStore(database)
    CachedQueryEmbeddings(voyage, store, model="voyage-3.5").embed_query("anger")
    CachedQueryEmbeddings(voyage, store, model="voyage-4").embed_query("anger")

    assert voyage.queries == ["anger", "anger"]
    assert sorted(row.model for row in _rows(database)) == ["voyage-3.5", "voyage-4"]


def test_the_key_separates_model_input_type_and_text():
    base = cache_key("voyage-3.5", "query", "anger")
    assert len(base) == 64
    assert base != cache_key("voyage-4", "query", "anger")
    assert base != cache_key("voyage-3.5", "document", "anger")
    assert base != cache_key("voyage-3.5", "query", "anger.")
    # A separator keeps the parts apart: ("ab", "c") must not collide with ("a", "bc").
    assert cache_key("ab", "c", "x") != cache_key("a", "bc", "x")


def test_a_row_records_what_it_was_made_from(cached, database):
    cached.embed_query("What is   anger?")

    (row,) = _rows(database)
    assert (row.model, row.input_type, row.text) == (MODEL, "query", "What is anger?")
    assert row.key == cache_key(MODEL, "query", "What is anger?")
    assert row.embedding == [14.0, 0.5, -0.25]


def test_documents_pass_through_uncached(cached, voyage, database):
    vectors = cached.embed_documents(["one passage", "another"])

    assert vectors == [[1.0, 2.0, 3.0], [1.0, 2.0, 3.0]]
    assert voyage.documents == [["one passage", "another"]]
    assert _rows(database) == []


def test_storing_the_same_key_twice_is_not_an_error(database):
    # Two requests can miss on the same new question at once; both then store it.
    store = QueryEmbeddingStore(database)
    key = cache_key(MODEL, "query", "anger")
    for _ in range(2):
        store.put(key, model=MODEL, input_type="query", text="anger", embedding=[1.0])

    assert len(_rows(database)) == 1


class BrokenStore:
    """A cache whose database is down."""

    def get(self, key):
        raise RuntimeError("database unreachable")

    def put(self, key, **row):
        raise RuntimeError("database unreachable")


def test_a_broken_cache_falls_back_to_voyage_instead_of_failing(voyage):
    cached = CachedQueryEmbeddings(voyage, BrokenStore(), model=MODEL)

    assert cached.embed_query("anger") == [5.0, 0.5, -0.25]
    assert voyage.queries == ["anger"]


def test_normalize_collapses_whitespace_only():
    assert normalize("  Right \t View\n") == "Right View"


def test_an_engine_given_a_cache_wraps_voyage_with_it(database, monkeypatch, voyage):
    monkeypatch.setattr("retrieval.query.VoyageAIEmbeddings", lambda **kwargs: voyage)
    store = QueryEmbeddingStore(database)

    engine = RetrievalEngine(db_url="sqlite://", embedding_model=MODEL, query_cache=store)

    assert isinstance(engine.embeddings, CachedQueryEmbeddings)
    engine.embeddings.embed_query("anger")
    engine.embeddings.embed_query("anger")
    assert voyage.queries == ["anger"]


def test_an_engine_without_a_cache_uses_voyage_directly(monkeypatch, voyage):
    monkeypatch.setattr("retrieval.query.VoyageAIEmbeddings", lambda **kwargs: voyage)

    engine = RetrievalEngine(db_url="sqlite://", embedding_model=MODEL)

    assert engine.embeddings is voyage
