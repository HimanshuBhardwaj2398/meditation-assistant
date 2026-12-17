"""ORM models for documents and chunks (see db/crud.py for operations)."""

import enum

from sqlalchemy import (
    BigInteger,
    Column,
    Computed,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Text,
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
