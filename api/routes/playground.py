"""Research playground. Keep the small /retrieve response independent of diagnostics."""

import logging
from time import perf_counter
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, PositiveInt, StringConstraints
from sqlalchemy import select

from api.deps import RetrieversDep, SessionDep
from api.limits import LimitsDep
from core.exceptions import SemanticUnavailableError
from db.schema import Document, DocumentStatus
from retrieval.answering import AnswerResponse, GroundedAnswerService
from retrieval.base import Retriever
from retrieval.query import SearchResult, SearchTrace, degraded
from retrieval.registry import EngineRetriever
from retrieval.utils import extract_header_paths

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/v1/playground", tags=["retrieval"])


class DocumentOption(BaseModel):
    id: int
    title: str


class DocumentOptions(BaseModel):
    items: list[DocumentOption]
    has_more: bool


@router.get("/documents")
def documents(
    session: SessionDep,
    q: Annotated[str, Query(max_length=200)] = "",
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DocumentOptions:
    """Look up completed documents without loading their text or metadata."""
    stmt = select(Document.id, Document.title).where(Document.status == DocumentStatus.COMPLETED)
    if term := q.strip():
        match = Document.title.icontains(term, autoescape=True)
        if term.isascii() and term.isdigit() and len(term) <= 18:
            match = match | (Document.id == int(term))
        stmt = stmt.where(match)
    rows = session.execute(
        stmt.order_by(Document.title, Document.id).offset(offset).limit(51)
    ).all()
    return DocumentOptions(
        items=[DocumentOption(id=row.id, title=row.title) for row in rows[:50]],
        has_more=len(rows) > 50,
    )


class PlaygroundRequest(BaseModel):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ]
    strategy: str
    compare_with: str | None = None
    k: int = Field(default=5, ge=1, le=12)
    fetch_k: int = Field(default=20, ge=5, le=40)
    score_threshold: float = Field(default=0.5, ge=0, le=1)
    document_ids: list[PositiveInt] = Field(default_factory=list, max_length=100)
    generate_answer: bool = False


class Passage(BaseModel):
    result: SearchResult
    headers: list[str]


class Run(BaseModel):
    degraded: bool = False
    strategy: str
    score_meaning: str | None = None
    items: list[Passage] = Field(default_factory=list)
    retrieved_count: int = 0
    duration_ms: float | None = None
    trace: SearchTrace | None = None
    error: str | None = None


def search(name: str, retriever: Retriever, request: PlaygroundRequest) -> Run:
    started = perf_counter()
    trace = None
    try:
        if isinstance(retriever, EngineRetriever):
            response = retriever.search_with_trace(
                request.question,
                k=request.k,
                fetch_k=request.fetch_k,
                score_threshold=request.score_threshold,
            )
            results, trace = response.results, response.trace
        else:
            results = retriever.retrieve(request.question, k=request.k)
    except SemanticUnavailableError:
        raise
    except Exception:
        logger.exception("Playground retrieval failed for %s", name)
        return Run(strategy=name, error="Search failed. Check the database and embedding provider.")
    # Keep the original rank and trace. The model sees only passages left after filtering.
    scope = set(request.document_ids)
    return Run(
        strategy=name,
        degraded=name in {"hybrid", "three_part", "sutta_map"} and degraded(),
        score_meaning=getattr(retriever, "score_meaning", None),
        retrieved_count=len(results),
        duration_ms=trace.duration_ms if trace else (perf_counter() - started) * 1000,
        trace=trace,
        items=[
            Passage(result=item, headers=extract_header_paths(item.metadata))
            for item in results
            if not scope or item.document_id in scope
        ],
    )


class PlaygroundResponse(BaseModel):
    runs: list[Run]
    answer: AnswerResponse | None
    answer_error: str | None


@router.post("")
def playground(
    request: PlaygroundRequest, retrievers: RetrieversDep, limits: LimitsDep
) -> PlaygroundResponse:
    """Compare ranked passages. Optionally synthesize one answer from the primary search."""
    names = [request.strategy]
    if request.compare_with is not None:
        names.append(request.compare_with)
    if len(set(names)) != len(names) or not all(name in retrievers for name in names):
        raise HTTPException(422, "Choose distinct strategies from the available list.")
    if "mmr" in names and request.fetch_k < request.k:
        raise HTTPException(422, "MMR needs at least as many candidates as requested results.")

    if request.generate_answer or "sutta_map" in names:
        limits.reserve_turn()
    runs = [search(name, retrievers[name], request) for name in names]
    answer = None
    answer_error = None
    if request.generate_answer and runs[0].items:
        try:
            answer = GroundedAnswerService().answer(
                request.question, [item.result for item in runs[0].items]
            )
        except Exception:
            logger.exception("Playground answer generation failed")
            answer_error = "Couldn’t generate an answer. Check the model configuration."
    return PlaygroundResponse(runs=runs, answer=answer, answer_error=answer_error)
