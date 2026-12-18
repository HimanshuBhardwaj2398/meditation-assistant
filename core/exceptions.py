"""
Central exception hierarchy for the meditation database project.

This module defines all custom exceptions used throughout the application,
organized in a clear hierarchy for proper error handling and categorization.
"""


class MeditationDBError(Exception):
    """
    Base exception for all meditation database errors.

    All custom exceptions in the application should inherit from this base class
    to allow catching all application-specific errors.
    """

    pass


# ============================================================================
# CONFIGURATION ERRORS
# ============================================================================


class ConfigurationError(MeditationDBError):
    """
    Raised when configuration validation or loading fails.

    Examples:
        - Missing required environment variables
        - Invalid configuration values
        - API keys not set
    """

    pass


# ============================================================================
# PIPELINE ERRORS
# ============================================================================


class PipelineError(MeditationDBError):
    """
    Base class for pipeline-related errors.

    This covers errors occurring during document ingestion pipeline execution.
    """

    pass


class ParsingError(PipelineError):
    """
    Raised when document parsing fails.

    Examples:
        - PDF extraction failure
        - URL fetch timeout
        - Invalid document format
        - Empty parsing result
    """

    pass


class ChunkingError(PipelineError):
    """
    Raised when text chunking fails.

    Examples:
        - Semantic chunking model loading failure
        - Empty text provided for chunking
        - Chunk size validation errors
    """

    pass


class EmbeddingError(PipelineError):
    """
    Raised when document embedding fails.

    Examples:
        - Vector store connection failure
        - Embedding API errors
        - Invalid embedding dimensions
    """

    pass


class DocumentBusyError(PipelineError):
    """
    Raised when another run holds a live processing claim on the document.

    The claim lapses when its run stops writing status for longer than the
    configured lease (INGESTION_LEASE_SECONDS), so retrying later succeeds
    once that run finishes or dies.
    """

    pass


class ProcessingLeaseLostError(PipelineError):
    """
    Raised when a run discovers another run has taken over its document.

    The run stops without writing anything: the document now belongs to the
    run that took it over.
    """

    pass


# ============================================================================
# DATABASE ERRORS
# ============================================================================


class DatabaseError(MeditationDBError):
    """
    Base class for database-related errors.

    This covers errors occurring during database operations.
    """

    pass


class DocumentNotFoundError(DatabaseError):
    """
    Raised when a requested document does not exist in the database.

    Examples:
        - Querying non-existent document ID
        - Attempting to resume processing for missing document
    """

    pass


class DuplicateDocumentError(DatabaseError):
    """
    Raised when attempting to ingest a document that already exists.

    Examples:
        - URL already ingested
        - PDF file path already exists in database
    """

    pass


class SchemaValidationError(DatabaseError):
    """
    Raised when database schema validation fails.

    Examples:
        - Missing required columns
        - Incompatible column types
        - Failed schema migration
    """

    pass


# ============================================================================
# VECTOR STORE ERRORS
# ============================================================================


class VectorStoreError(MeditationDBError):
    """
    Raised when vector store operations fail.

    Examples:
        - Adding or deleting embeddings fails
        - Vector store returns inconsistent IDs
    """

    pass


class DatabaseConnectionError(VectorStoreError):
    """
    Raised when the vector store's database connection fails.

    Examples:
        - Invalid connection string
        - Database unreachable
    """

    pass


# ============================================================================
# COLLECTION ERRORS
# ============================================================================


class CollectionError(MeditationDBError):
    """
    Raised when collection management operations fail.

    Examples:
        - Failed to delete embeddings from vector store
        - Collection not found
        - Operation failed on both databases
    """

    pass


class EmbeddingSyncError(CollectionError):
    """
    Raised when app DB and vector store are out of sync.

    Examples:
        - Orphaned embeddings in vector store
        - Missing embeddings for chunks in app DB
        - UUID mismatch between databases
    """

    pass


# ============================================================================
# SUTTA MAP ERRORS
# ============================================================================


class SuttaMapError(MeditationDBError):
    """
    Raised when the sutta map's curated data or tables cannot be used.

    Examples:
        - data/suttamap/sources.yaml is missing or not valid YAML
        - A curated entry has an unknown field
    """

    pass


class SuttaMapCheckError(SuttaMapError):
    """
    Raised when curated data breaks a leakage or licence rule.

    ``problems`` holds one plain sentence per broken rule, so a CLI can list them all
    instead of stopping at the first.
    """

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("sutta map checks failed:\n" + "\n".join(f"- {p}" for p in problems))


class SemanticUnavailableError(MeditationDBError):
    """Query embedding quota exhausted or provider unavailable.

    ``retry_after`` is how many seconds a client should wait before trying again.
    """

    def __init__(self, retry_after: int = 60):
        super().__init__(f"Semantic search unavailable; retry in {retry_after} s")
        self.retry_after = retry_after
