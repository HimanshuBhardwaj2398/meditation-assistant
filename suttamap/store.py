"""The sutta map's reads from the database.

ORM reads run anywhere. The three raw-SQL reads need Postgres: pgvector's <=>
operator and websearch_to_tsquery. At ~4k cards and ~7k chunks no extra index
is needed; past ~100k chunks, add an expression index on cmetadata->>'uuid'.

Every read opens its own short session; nothing here writes.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Optional, Protocol

from sqlalchemy import and_, bindparam, or_, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from db.database import Database
from db.schema import MapNeed, NeedSutta, SuttaCard, SuttaLink
from retrieval.query import SearchResult
from suttamap.curated import Need

# Caution entries never boost a sutta; they wait for the answer layer.
ROLE_ORDER = {"core": 0, "supporting": 1, "advanced": 2}

CARD_VECTOR_SQL = text(
    """
    SELECT e.cmetadata->>'uid'
      FROM langchain_pg_embedding e
      JOIN langchain_pg_collection col ON col.uuid = e.collection_id
     WHERE col.name = :collection
     ORDER BY e.embedding <=> CAST(:vector AS vector)
     LIMIT :k
    """
)
# The card tables keyword search may read; a table name cannot be a bind parameter.
CARD_TABLES = ("suttamap_cards", "suttamap_descriptions")
_CARD_KEYWORD = """
    SELECT uid
      FROM {table}, websearch_to_tsquery('english', :query) AS q
     WHERE card_text_tsv @@ q
     ORDER BY ts_rank(card_text_tsv, q) DESC, uid
     LIMIT :k
"""
BEST_CHUNKS_SQL = text(
    """
    SELECT uuid, chunk_text, chunk_index, document_id, title, chunk_metadata, distance
      FROM (
        SELECT c.uuid, c.chunk_text, c.chunk_index, c.document_id, d.title, c.chunk_metadata,
               e.embedding <=> CAST(:vector AS vector) AS distance,
               row_number() OVER (PARTITION BY c.document_id
                                  ORDER BY e.embedding <=> CAST(:vector AS vector)) AS place
          FROM langchain_pg_embedding e
          JOIN langchain_pg_collection col ON col.uuid = e.collection_id
          JOIN chunks c ON c.uuid = e.cmetadata->>'uuid'
          JOIN documents d ON d.id = c.document_id
         WHERE col.name = :collection AND c.document_id IN :document_ids
      ) ranked
     WHERE place <= :per_document
     ORDER BY distance
    """
).bindparams(bindparam("document_ids", expanding=True))


def description_index_ready(database: Database, collection: str) -> bool:
    """Only advertise the optional API strategy after every card has a current vector."""
    if database.engine.dialect.name != "postgresql":
        return False
    try:
        with database.engine.connect() as conn:
            if not conn.scalar(text("SELECT to_regclass('suttamap_descriptions')")):
                return False
            return bool(
                conn.scalar(
                    text("""
                WITH vectors AS (
                    SELECT e.cmetadata->>'uid' AS uid, e.cmetadata->>'text_md5' AS digest
                    FROM langchain_pg_embedding e
                    JOIN langchain_pg_collection col ON col.uuid = e.collection_id
                    WHERE col.name = :collection AND e.embedding IS NOT NULL
                )
                SELECT count(*) > 0
                   AND count(*) = (SELECT count(*) FROM suttamap_cards)
                   AND count(*) = (SELECT count(*) FROM vectors)
                   AND count(*) = count(DISTINCT d.uid)
                FROM suttamap_descriptions d
                JOIN suttamap_cards c ON c.uid = d.uid AND c.document_id IS NOT NULL
                JOIN vectors v ON v.uid = d.uid AND v.digest = md5(d.card_text)
            """),
                    {"collection": collection},
                )
            )
    except SQLAlchemyError:
        logging.getLogger(__name__).warning(
            "Unable to verify description index, omitting sutta_cards"
        )
        return False


@dataclass(frozen=True)
class GuidanceHit:
    need: str
    sutta_uid: str
    role: str
    source_id: str


@dataclass(frozen=True)
class Link:
    src_uid: str
    dst_uid: str
    kind: str


class SuttaMapStore(Protocol):
    def needs(self) -> list[Need]: ...
    def guidance_for(self, needs: list[str]) -> list[GuidanceHit]: ...
    def card_vector_search(self, vector: list[float], k: int) -> list[str]: ...
    def card_keyword_search(self, terms: list[str], k: int) -> list[str]: ...
    def linked(self, uids: list[str]) -> list[Link]: ...
    def documents_for(self, uids: list[str]) -> dict[str, int]: ...
    def uids_for_documents(self, document_ids: list[int]) -> dict[int, str]: ...
    def best_chunks(
        self, vector: list[float], document_ids: list[int], per_document: int
    ) -> list[SearchResult]: ...


def _vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{float(x):.8g}" for x in vector) + "]"


def _or_query(terms: list[str]) -> str:
    """Any term may match. Quotes and a leading minus are search syntax, so drop them."""
    cleaned = [t.replace('"', " ").strip().lstrip("-").strip() for t in terms]
    return " OR ".join(t for t in cleaned if t)


class PgSuttaMapStore:
    def __init__(
        self,
        card_collection: str,
        chunk_collection: str,
        session_scope: Optional[Callable[[], AbstractContextManager[Session]]] = None,
        card_table: str = "suttamap_cards",
    ):
        if card_table not in CARD_TABLES:
            raise ValueError(f"unknown card table {card_table!r}; expected one of {CARD_TABLES}")
        self._cards = card_collection
        self._chunks = chunk_collection
        self._scope = session_scope
        self._table = card_table
        self._keyword_sql = text(_CARD_KEYWORD.format(table=card_table))

    @property
    def card_collection(self) -> str:
        return self._cards

    @property
    def card_table(self) -> str:
        return self._table

    def _session(self) -> AbstractContextManager[Session]:
        if self._scope is not None:
            return self._scope()
        from db.database import session_scope

        return session_scope()

    def needs(self) -> list[Need]:
        columns = (
            MapNeed.slug,
            MapNeed.label,
            MapNeed.description,
            MapNeed.parent,
            MapNeed.example_phrasings,
            MapNeed.canonical_terms,
        )
        with self._session() as s:
            rows = s.execute(select(*columns).order_by(MapNeed.slug)).all()
        return [
            Need(
                slug=slug,
                label=label,
                description=description,
                parent=parent,
                example_phrasings=list(phrasings or []),
                canonical_terms=list(terms or []),
            )
            for slug, label, description, parent, phrasings, terms in rows
        ]

    def guidance_for(self, needs: list[str]) -> list[GuidanceHit]:
        """Core before supporting before advanced; within a role, needs in the order given."""
        if not needs:
            return []
        columns = (
            NeedSutta.need_slug,
            NeedSutta.sutta_uid,
            NeedSutta.role,
            NeedSutta.source_id,
            NeedSutta.position,
        )
        with self._session() as s:
            rows = s.execute(
                select(*columns).where(NeedSutta.need_slug.in_(needs), NeedSutta.role != "caution")
            ).all()
        hits = [
            (GuidanceHit(need, uid, role, source), position)
            for need, uid, role, source, position in rows
        ]
        hits.sort(key=lambda h: (ROLE_ORDER.get(h[0].role, 9), needs.index(h[0].need), h[1]))
        return [hit for hit, _ in hits]

    def linked(self, uids: list[str]) -> list[Link]:
        """Symmetric kinds are stored once, so match either end; next_step reads forward only."""
        if not uids:
            return []
        with self._session() as s:
            rows = s.execute(
                select(SuttaLink.src_uid, SuttaLink.dst_uid, SuttaLink.kind).where(
                    or_(
                        SuttaLink.src_uid.in_(uids),
                        and_(SuttaLink.dst_uid.in_(uids), SuttaLink.kind != "next_step"),
                    )
                )
            ).all()
        return [Link(src, dst, kind) for src, dst, kind in rows]

    def documents_for(self, uids: list[str]) -> dict[str, int]:
        if not uids:
            return {}
        with self._session() as s:
            rows = s.execute(
                select(SuttaCard.uid, SuttaCard.document_id).where(
                    SuttaCard.uid.in_(uids), SuttaCard.document_id.is_not(None)
                )
            ).all()
            return {uid: int(doc) for uid, doc in rows}

    def uids_for_documents(self, document_ids: list[int]) -> dict[int, str]:
        if not document_ids:
            return {}
        with self._session() as s:
            rows = s.execute(
                select(SuttaCard.document_id, SuttaCard.uid).where(
                    SuttaCard.document_id.in_(document_ids)
                )
            ).all()
            return {int(doc): uid for doc, uid in rows}

    def card_vector_search(self, vector: list[float], k: int) -> list[str]:
        with self._session() as s:
            params = {"collection": self._cards, "vector": _vector_literal(vector), "k": k}
            return [uid for (uid,) in s.execute(CARD_VECTOR_SQL, params)]

    def card_keyword_search(self, terms: list[str], k: int) -> list[str]:
        query = _or_query(terms)
        if not query:
            return []
        with self._session() as s:
            return [uid for (uid,) in s.execute(self._keyword_sql, {"query": query, "k": k})]

    def best_chunks(
        self, vector: list[float], document_ids: list[int], per_document: int
    ) -> list[SearchResult]:
        """The closest chunks of each document, nearest first; score is a cosine distance."""
        if not document_ids:
            return []
        params = {
            "collection": self._chunks,
            "vector": _vector_literal(vector),
            "document_ids": list(document_ids),
            "per_document": per_document,
        }
        with self._session() as s:
            return [
                SearchResult(
                    text=row[1],
                    chunk_index=row[2],
                    document_id=int(row[3]),
                    source_title=row[4],
                    metadata=dict(row[5] or {}),
                    chunk_uuid=row[0],
                    score=float(row[6]),
                )
                for row in s.execute(BEST_CHUNKS_SQL, params)
            ]
