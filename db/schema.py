"""ORM models for documents and chunks (see db/crud.py for operations)."""

import enum

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Computed,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.sql import func

Base = declarative_base()


class DocumentStatus(enum.Enum):
    """Enumeration for document status."""

    PENDING = "pending"
    PARSING = "parsing"
    PARSED = "parsed"
    CHUNKING = "chunking"
    CHUNKED = "chunked"
    EMBEDDING = "embedding"
    COMPLETED = "completed"
    FAILED = "failed"


class Document(Base):
    __tablename__ = "documents"

    # Primary Key
    id = Column(BigInteger, primary_key=True)

    # Source Information
    title = Column(Text, nullable=False)
    file_path = Column(
        Text,
        nullable=True,
        unique=True,
        index=True,
        comment="Original source: URL or file path (unique — the DB enforces the dup guard)",
    )
    description = Column(Text, nullable=True)

    # Content
    markdown = Column(Text, nullable=True)

    # Metadata
    doc_metadata = Column(JSONB, nullable=True, default=dict)
    tags = Column(ARRAY(Text), nullable=True, default=list)

    # Pipeline Status
    status = Column(
        Enum(DocumentStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=DocumentStatus.PENDING,
        nullable=False,
        index=True,  # Add index for filtering by status
    )
    status_details = Column(
        Text,
        nullable=True,
        comment="Error messages or status information from pipeline stages",
    )
    processing_token = Column(
        Text,
        nullable=True,
        comment=(
            "Claim held by the ingestion run processing this document; NULL when idle. "
            "Every status write refreshes updated_at, which is the claim's heartbeat."
        ),
    )

    # Temporary Chunk Storage (cleared after successful embedding)
    chunks = Column(
        JSONB,
        nullable=True,
        comment="Serialized chunks before embedding (temporary storage)",
    )

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relationships
    document_chunks = relationship(
        "Chunk",
        back_populates="parent_document",
        cascade="all, delete-orphan",
    )

    def __repr__(self):
        """Provides a developer-friendly representation of the object."""
        return f"<Document(id={self.id}, title='{self.title}', status={self.status.value})>"


class Chunk(Base):
    """
    Chunk model for storing chunk-level metadata.

    This table stores metadata about individual chunks and maintains relationships
    with parent documents. The actual vector embeddings are stored separately by
    LangChain in the langchain_pg_embedding table, linked via UUID.
    """

    __tablename__ = "chunks"

    # Primary Key
    id = Column(BigInteger, primary_key=True, autoincrement=True)

    # UUID for linking with LangChain embeddings table
    uuid = Column(
        Text,
        unique=True,
        nullable=False,
        comment="UUID linking to langchain_pg_embedding table",
    )

    # Parent Relationship
    document_id = Column(
        BigInteger,
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Chunk Content
    chunk_text = Column(Text, nullable=False)
    chunk_text_tsv = Column(
        TSVECTOR,
        Computed("to_tsvector('english', chunk_text)", persisted=True),
        nullable=True,
        comment="Generated tsvector powering GIN-indexed full-text search",
    )
    chunk_index = Column(
        Integer,
        nullable=False,
        comment="Position in parent document (0-indexed)",
    )

    # Metadata
    chunk_metadata = Column(
        JSONB,
        nullable=True,
        default=dict,
        comment="Header hierarchy, semantic boundaries, etc.",
    )

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    parent_document = relationship("Document", back_populates="document_chunks")

    __table_args__ = (Index("ix_chunks_chunk_text_tsv", "chunk_text_tsv", postgresql_using="gin"),)

    def __repr__(self):
        """Provides a developer-friendly representation of the object."""
        return f"<Chunk(id={self.id}, doc_id={self.document_id}, index={self.chunk_index})>"


# ---------------------------------------------------------------------------
# Sutta map (docs/plans/2026-12-17-sutta-map-design.md): a rebuildable cache of
# data/suttamap/*.yaml plus derived cards and links. Built by `python -m suttamap.build`.
# ---------------------------------------------------------------------------


class MapSource(Base):
    __tablename__ = "suttamap_sources"

    id = Column(Text, primary_key=True)
    name = Column(Text, nullable=False)
    url = Column(Text, nullable=False)
    licence = Column(Text, nullable=False)
    author = Column(Text, nullable=True)
    tradition = Column(Text, nullable=True)
    side = Column(Text, nullable=False, comment="map | eval: eval sources never feed the map")
    storage = Column(Text, nullable=False, comment="text_ok | refs_only")


class MapNeed(Base):
    __tablename__ = "suttamap_needs"

    slug = Column(Text, primary_key=True)
    label = Column(Text, nullable=False)
    description = Column(Text, nullable=False)
    parent = Column(Text, nullable=True)
    example_phrasings = Column(JSONB, nullable=False, default=list)
    canonical_terms = Column(JSONB, nullable=False, default=list)


class NeedSutta(Base):
    __tablename__ = "suttamap_need_suttas"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    need_slug = Column(
        Text, ForeignKey("suttamap_needs.slug", ondelete="CASCADE"), nullable=False, index=True
    )
    sutta_uid = Column(Text, nullable=False, index=True)
    role = Column(Text, nullable=False, comment="core | supporting | advanced | caution")
    source_id = Column(Text, ForeignKey("suttamap_sources.id"), nullable=False)
    note = Column(Text, nullable=False, default="")
    position = Column(Integer, nullable=False, comment="Order in guidance.yaml; a tie-break")

    __table_args__ = (
        UniqueConstraint("need_slug", "sutta_uid", "source_id", name="uq_suttamap_need_suttas"),
    )


class SuttaCard(Base):
    __tablename__ = "suttamap_cards"

    uid = Column(Text, primary_key=True)
    document_id = Column(
        BigInteger, ForeignKey("documents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title = Column(Text, nullable=True)
    pali_title = Column(Text, nullable=True)
    blurb = Column(Text, nullable=True)
    level = Column(Text, nullable=True, comment="SuttaCentral difficulty; set for DN and MN only")
    card_text = Column(Text, nullable=False)
    card_text_tsv = Column(
        TSVECTOR,
        Computed("to_tsvector('english', card_text)", persisted=True),
        nullable=True,
        comment="Generated tsvector for keyword search over cards",
    )
    card_level = Column(Text, nullable=False, default="v0", comment="v0: SuttaCentral; v1: deep")
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        Index("ix_suttamap_cards_card_text_tsv", "card_text_tsv", postgresql_using="gin"),
    )


class SuttaDescription(Base):
    """What one sutta holds and what it is for, written from its own text (round 2).

    A cache of data/suttamap/descriptions/*.jsonl, loaded by `python -m suttamap.build
    descriptions`. card_text is what the sutta_cards arm searches, by keyword here and
    by vector in the sutta_cards_v1 collection.
    """

    __tablename__ = "suttamap_descriptions"

    uid = Column(Text, ForeignKey("suttamap_cards.uid", ondelete="CASCADE"), primary_key=True)
    fields = Column(JSONB, nullable=False, comment="The description as written, every field")
    card_text = Column(Text, nullable=False, comment="Names, blurb and description, for search")
    card_text_tsv = Column(
        TSVECTOR,
        Computed("to_tsvector('english', card_text)", persisted=True),
        nullable=True,
        comment="Generated tsvector for keyword search over descriptions",
    )
    model_version = Column(Text, nullable=False, comment="Which model and prompt wrote it")
    reviewed = Column(Boolean, nullable=False, default=False, server_default="false")
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        Index("ix_suttamap_descriptions_card_text_tsv", "card_text_tsv", postgresql_using="gin"),
    )


class SuttaLink(Base):
    __tablename__ = "suttamap_links"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    src_uid = Column(Text, nullable=False, index=True)
    dst_uid = Column(Text, nullable=False, index=True)
    kind = Column(Text, nullable=False, comment="parallel | same_formula | next_step")
    source_id = Column(Text, ForeignKey("suttamap_sources.id"), nullable=True)

    __table_args__ = (UniqueConstraint("src_uid", "dst_uid", "kind", name="uq_suttamap_links"),)


class QueryEmbedding(Base):
    """A cached query vector, so asking the same question again skips the embedding API.

    A row is only valid for exactly what it was made from: the model, the input type
    (Voyage embeds queries and documents differently) and the tidied text. All three
    go into ``key``; see ``retrieval/embedding_cache.py``.
    """

    __tablename__ = "query_embedding_cache"

    key = Column(
        Text,
        primary_key=True,
        comment="SHA-256 hex of model, input type and text: one fixed-size lookup key",
    )
    model = Column(Text, nullable=False, comment="Embedding model that made the vector")
    input_type = Column(Text, nullable=False, comment="'query' or 'document'")
    text = Column(Text, nullable=False, comment="The tidied text that was embedded")
    embedding = Column(JSONB, nullable=False, comment="The vector, as a JSON array of floats")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    def __repr__(self):
        return f"<QueryEmbedding(model={self.model}, text={self.text[:40]!r})>"
