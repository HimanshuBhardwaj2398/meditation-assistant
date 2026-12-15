"""Request-scoped dependencies."""

from collections.abc import Iterator, Mapping
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from db.database import Database, get_database
from retrieval.base import Retriever
from retrieval.registry import default_retrievers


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
    """The search strategies, keyed by name: {"similarity": ..., "mmr": ..., ...}.

    Crude on purpose, for now: unless a test injected fakes, this builds a fresh
    ``RetrievalEngine`` on every request, and the engine's first search opens a new
    connection pool to Neon. Step 3 of the retrieval API arc builds it once, at
    startup.
    """
    injected: Mapping[str, Retriever] | None = request.app.state.retrievers
    return injected if injected is not None else default_retrievers()


RetrieversDep = Annotated[Mapping[str, Retriever], Depends(get_retrievers)]
