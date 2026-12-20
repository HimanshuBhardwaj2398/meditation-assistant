"""Response models: the API's contract, which is also what the TypeScript client
will be generated from at step 2.

Routes convert ORM rows into these models inside the request's session, so
nothing lazy-loads after the session has closed.
"""

from datetime import datetime
from typing import TYPE_CHECKING, Annotated

from pydantic import AnyHttpUrl, BaseModel, Field, StringConstraints, ValidationError

from db.schema import Chunk, Document, DocumentStatus
from observability.execution import Execution
from retrieval.utils import extract_header_paths

if TYPE_CHECKING:
    from retrieval.query import SearchResult


class DocumentSummary(BaseModel):
    """One document, as it appears in a list."""

    id: int
    title: str
    uid: str | None  # SuttaCentral uid, e.g. "mn10"; None for PDFs and web pages
    nikaya: str | None  # "dn", "mn", "sn", "an", "kn"
    status: DocumentStatus

    @classmethod
    def from_row(cls, doc: Document) -> "DocumentSummary":
        meta = doc.doc_metadata or {}
        return cls(
            id=doc.id,
            title=doc.title,
            uid=meta.get("uid"),
            nikaya=meta.get("nikaya"),
            status=doc.status,
        )


class DocumentPage(BaseModel):
    """One page of the document collection."""

    items: list[DocumentSummary]
    total: int
    limit: int
    offset: int


class DocumentDetail(DocumentSummary):
    """The document fields the reader can show above its chunks."""

    description: str | None
    tags: list[str]
    source: str | None
    reading_url: AnyHttpUrl | None
    author_uid: str | None
    lang: str | None
    doc_type: str | None
    category: str | None
    created_at: datetime

    @classmethod
    def from_row(cls, doc: Document) -> "DocumentDetail":
        meta = doc.doc_metadata or {}

        def metadata_text(key: str) -> str | None:
            value = meta.get(key)
            if isinstance(value, str):
                return value.strip() or None
            return None

        reading_url = None
        if url := metadata_text("reading_url"):
            try:
                reading_url = AnyHttpUrl(url)
            except ValidationError:
                pass  # A malformed legacy link should not prevent reading the document.

        return cls(
            **DocumentSummary.from_row(doc).model_dump(),
            description=doc.description,
            tags=doc.tags or [],
            source=metadata_text("source"),
            reading_url=reading_url,
            author_uid=metadata_text("author_uid"),
            lang=metadata_text("lang"),
            doc_type=metadata_text("type"),
            category=metadata_text("category"),
            created_at=doc.created_at,
        )


class ChunkOut(BaseModel):
    """One chunk, in reading order."""

    uuid: str
    chunk_index: int
    text: str
    headers: list[str]

    @classmethod
    def from_row(cls, chunk: Chunk) -> "ChunkOut":
        return cls(
            uuid=chunk.uuid,
            chunk_index=chunk.chunk_index,
            text=chunk.chunk_text,
            headers=extract_header_paths(chunk.chunk_metadata),
        )


class ChunkList(BaseModel):
    """All chunks of one document. Not paged: even the longest sutta has few."""

    document_id: int
    items: list[ChunkOut]


class RetrieveRequest(BaseModel):
    # `examples` is what /docs pre-fills in "Try it out"; without one it sends
    # the placeholder "string", which is not a strategy the route accepts.
    question: str = Field(
        min_length=1,
        max_length=4000,
        description="The user's question, which the engine will try to answer.",
        examples=["How do I deal with restlessness while meditating ?"],
    )
    strategy: str = Field(
        min_length=1,
        max_length=64,
        description=(
            "Choose a name from GET /v1/strategies. "
            "sutta_cards searches descriptions and returns source passages."
        ),
        examples=["hybrid"],
    )
    k: int = Field(default=5, gt=0, le=20, description="The number of results to return.")


class RetrievedChunk(BaseModel):
    chunk_uuid: str | None
    document_id: int | None
    rank: int
    uid: str | None
    title: str | None
    text: str
    score: float | None

    @classmethod
    def from_result(cls, result: "SearchResult") -> "RetrievedChunk":
        return cls(
            chunk_uuid=result.chunk_uuid,
            document_id=result.document_id,
            rank=result.rank,
            uid=result.metadata.get("uid"),
            title=result.source_title,
            text=result.text,
            score=result.score,
        )


class RetrieveResponse(BaseModel):
    """The strategy used and its retrieved chunks, best first."""

    strategy: str
    items: list[RetrievedChunk]
    degraded: bool = False


ASK_METHODS = ("hybrid", "three_part", "sutta_lookup", "sutta_map")


class AnswerRequest(BaseModel):
    """Auto prioritizes named sources. Explicit choices must be advertised by the API."""

    strategy: str = "auto"

    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)] = Field(
        max_length=1000,
        description="The question to answer from the texts.",
        examples=["What is the simile of the saw?"],
    )
    k: int = Field(default=5, ge=1, le=10, description="How many passages to search for.")


class CitationOut(BaseModel):
    """One passage the model was shown. ``number`` n is the ``[n]`` in the answer."""

    number: int
    chunk_uuid: str | None
    document_id: int | None
    uid: str | None
    title: str | None
    header_path: str | None
    excerpt: str


class AnswerOut(BaseModel):
    """A grounded answer, the passages it cites, and everything search found."""

    question: str
    answer: str
    execution: Execution | None = None
    citations: list[CitationOut]
    passages: list[RetrievedChunk]
    degraded: bool = Field(
        default=False,
        description="True when semantic search was unavailable and passages came from "
        "keyword search alone.",
    )


class StrategyOut(BaseModel):
    """One search strategy a client can name in POST /v1/retrieve."""

    name: str
    score_meaning: str | None = Field(
        description="What `score` means in this strategy's results; null if it does not say."
    )


class StrategyList(BaseModel):
    """Every strategy this API runs, by name."""

    items: list[StrategyOut]
    ask_methods: list[str] = Field(default_factory=list)
    ask_stream: bool = True
