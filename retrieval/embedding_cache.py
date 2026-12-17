"""A database cache for query embeddings, wrapped around the real embedder.

``CachedQueryEmbeddings`` has the same methods as the Voyage embedder it wraps, so
whatever calls it (PGVector) cannot tell the difference. This shape, same interface
plus one extra behaviour, is the decorator pattern.

Three rules keep it safe:

1. The key holds everything that changes the vector: model, input type and text.
   A cache that returns a wrong vector does not crash; it quietly returns worse
   passages. So the key errs on the side of a miss.
2. The text is tidied (whitespace collapsed) *before* it is embedded, so the key
   always describes exactly what Voyage saw. Case is kept: "Right View" may not
   mean "right view".
3. The cache is only an optimisation. If its database fails, the query goes to
   Voyage as if there were no cache, and the failure is logged.
"""

from __future__ import annotations

import hashlib
import logging
from typing import Protocol

from langchain_core.embeddings import Embeddings
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from core.exceptions import SemanticUnavailableError
from core.limits import TokenBucket
from db.database import Database
from db.schema import QueryEmbedding

logger = logging.getLogger(__name__)

QUERY = "query"
_SEPARATOR = "\x1f"  # ASCII unit separator: cannot appear in a model name or input type


def normalize(text: str) -> str:
    """Collapse runs of whitespace and trim. Nothing else: case can carry meaning."""
    return " ".join(text.split())


def cache_key(model: str, input_type: str, text: str) -> str:
    """A fixed-length fingerprint of everything that determines the vector."""
    raw = _SEPARATOR.join((model, input_type, text))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class EmbeddingStore(Protocol):
    def get(self, key: str) -> list[float] | None: ...

    def put(
        self, key: str, *, model: str, input_type: str, text: str, embedding: list[float]
    ) -> None: ...


class QueryEmbeddingStore:
    """Reads and writes ``query_embedding_cache``. Each call is its own transaction."""

    def __init__(self, database: Database, *, public_limit: int | None = None):
        self._public_limit = public_limit
        self._database = database

    def get(self, key: str) -> list[float] | None:
        with self._database.session_scope() as session:
            row = session.get(QueryEmbedding, key)
            return list(row.embedding) if row is not None else None

    def put(
        self, key: str, *, model: str, input_type: str, text: str, embedding: list[float]
    ) -> None:
        """Insert, or do nothing if the key exists.

        Two requests can miss on the same new question at the same moment, and both
        then store it. "Check, then insert" would still race; letting the database
        skip the duplicate inside one statement cannot.
        """
        values = {
            "key": key,
            "model": model,
            "input_type": input_type,
            "text": text if self._public_limit is None else "",
            "embedding": embedding,
        }
        with self._database.session_scope() as session:
            if self._public_limit is not None:
                # Cap new entries without evicting existing local queries. Simultaneous
                # misses can overshoot by the number of concurrent requests.
                size = session.scalar(select(func.count()).select_from(QueryEmbedding))
                if size is not None and size >= self._public_limit:
                    return
            insert = (
                sqlite_insert if session.get_bind().dialect.name == "sqlite" else postgresql_insert
            )
            session.execute(insert(QueryEmbedding).values(**values).on_conflict_do_nothing())


class CachedQueryEmbeddings(Embeddings):
    """Caches ``embed_query``; ``embed_documents`` passes straight through.

    Only queries are cached: documents are embedded once, at ingestion, and stored
    with their chunks already.
    """

    def __init__(
        self,
        inner: Embeddings,
        store: EmbeddingStore,
        *,
        model: str,
        bucket: TokenBucket | None = None,
    ):
        self._bucket = bucket
        self.inner = inner
        self._store = store
        self._model = model

    def embed_query(self, text: str) -> list[float]:
        text = normalize(text)
        key = cache_key(self._model, QUERY, text)

        try:
            cached = self._store.get(key)
        except Exception:
            logger.warning("Query cache read failed; embedding without it", exc_info=True)
            cached = None
        if cached is not None:
            logger.debug("Query cache hit")
            return cached

        if self._bucket is not None and (wait := self._bucket.retry_after()):
            raise SemanticUnavailableError(retry_after=wait)
        try:
            vector = self.inner.embed_query(text)
        except Exception as exc:
            if self._bucket is None:
                raise
            logger.warning("Query embedding failed (%s)", type(exc).__name__)
            # A provider outage has no known end; a minute is a guess.
            raise SemanticUnavailableError(retry_after=60) from exc
        try:
            self._store.put(key, model=self._model, input_type=QUERY, text=text, embedding=vector)
        except Exception:
            logger.warning("Query cache write failed; the vector was still returned", exc_info=True)
        return vector

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.inner.embed_documents(texts)
