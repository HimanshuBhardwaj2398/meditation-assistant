"""Request-scoped dependencies."""

from collections.abc import Iterator, Mapping
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from db.database import Database, get_database
from retrieval.answering import GroundedAnswerService
from retrieval.base import Retriever


def get_session(request: Request) -> Iterator[Session]:
    """One ``session_scope()`` per request: the route is the caller that owns the
    transaction (CRUD methods flush, never commit)."""
    database: Database = request.app.state.database or get_database()
    with database.session_scope() as session:
        yield session


# scope="function": commit/rollback runs when the route returns, before the
# response is sent, so a failed commit becomes a 500 instead of a 200 that lied.
SessionDep = Annotated[Session, Depends(get_session, scope="function")]


def get_retrievers(request: Request) -> Mapping[str, Retriever]:
    """Return the shared search strategies initialized at startup."""
    retrievers: Mapping[str, Retriever] | None = getattr(request.app.state, "retrievers", None)
    if retrievers is None:
        raise RuntimeError("The application lifespan must initialize the retrievers.")
    return retrievers


RetrieversDep = Annotated[Mapping[str, Retriever], Depends(get_retrievers)]


def get_answer_service(request: Request) -> GroundedAnswerService:
    """Return the answer service built at startup (or injected by a test)."""
    service: GroundedAnswerService | None = getattr(request.app.state, "answer_service", None)
    if service is None:
        raise RuntimeError("The application lifespan must initialize the answer service.")
    return service


AnswerServiceDep = Annotated[GroundedAnswerService, Depends(get_answer_service)]
