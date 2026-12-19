"""One vector per sutta card, in its own PGVector collection.

Resumable: a card whose text hash already sits in the collection is skipped, and
the CLI commits one batch at a time. Card vectors carry uid/kind/text_md5 and never
the document_id key: ingestion's delete_document_vectors deletes by that key in
every collection.
"""

from __future__ import annotations

import hashlib
from typing import Any, NamedTuple

from langchain_core.documents import Document
from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

CARD_KIND = "sutta_card"

EXISTING_SQL = text(
    """
    SELECT e.cmetadata->>'uid', e.cmetadata->>'text_md5'
      FROM langchain_pg_embedding e
      JOIN langchain_pg_collection col ON col.uuid = e.collection_id
     WHERE col.name = :collection
    """
)
DELETE_SQL = text(
    """
    DELETE FROM langchain_pg_embedding e
     USING langchain_pg_collection col
     WHERE col.uuid = e.collection_id AND col.name = :collection
       AND e.cmetadata->>'uid' IN :uids
    """
).bindparams(bindparam("uids", expanding=True))


class CardText(NamedTuple):
    uid: str
    text: str


def text_md5(value: str) -> str:
    return hashlib.md5(value.encode("utf-8")).hexdigest()


def card_document(card: CardText) -> Document:
    return Document(
        id=f"card:{card.uid}",
        page_content=card.text,
        metadata={"uid": card.uid, "kind": CARD_KIND, "text_md5": text_md5(card.text)},
    )


def existing_hashes(session: Session, collection: str) -> dict[str, str]:
    """Card hashes already stored. A collection that does not exist yet has none."""
    return {uid: md5 for uid, md5 in session.execute(EXISTING_SQL, {"collection": collection})}


def stale_cards(cards: list[CardText], existing: dict[str, str]) -> list[CardText]:
    return [c for c in cards if existing.get(c.uid) != text_md5(c.text)]


def embed_batch(session: Any, manager: Any, cards: list[CardText], collection: str) -> int:
    """Embed one batch and swap its vectors in. Flushes; the caller commits."""
    docs = [card_document(c) for c in cards]
    vectors = manager.compute_embeddings(docs)  # before deleting: a Voyage failure leaves no gap
    session.execute(DELETE_SQL, {"collection": collection, "uids": [c.uid for c in cards]})
    manager.stage_vectors(session, docs, vectors, collection_name=collection)
    return len(docs)
