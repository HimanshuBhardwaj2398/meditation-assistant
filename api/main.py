"""App factory for the corpus API.

Run against the database in ``.env`` (``DB_URL``)::

    poetry run uvicorn api.main:app --reload

Open /docs for Swagger. The React build in console/dist is served at /workbench/ when present.
"""

from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from api.errors import UnexpectedErrors
from api.limits import Limits, check_request
from api.routes import answer, chat, documents, playground, retrieve, status, strategies
from config.settings import APISettings, SuttaMapSettings
from core.exceptions import SemanticUnavailableError
from core.limits import TokenBucket
from db.database import Database, get_database
from observability.langfuse import get_langfuse_tracer
from retrieval.answering import GroundedAnswerService
from retrieval.base import Retriever
from retrieval.embedding_cache import QueryEmbeddingStore
from retrieval.query import RetrievalEngine
from retrieval.registry import default_retrievers, question_strategy_registry
from suttamap.store import description_index_ready

WORKBENCH_DIR = Path(__file__).resolve().parents[1] / "console" / "dist"


def create_app(
    database: Database | None = None,
    retrievers: Mapping[str, Retriever] | None = None,
    answer_service: GroundedAnswerService | None = None,
) -> FastAPI:
    """Build the app.

    ``database`` is the injection seam: tests pass a SQLite-backed ``Database``;
    ``None`` means the process default from settings, resolved on the first
    request rather than at import, so importing this module never connects.

    ``retrievers`` is the same kind of seam for search: tests pass fakes keyed by
    strategy name; ``None`` means the real ones from ``retrieval/registry.py``.

    ``answer_service`` is the seam for answer writing: tests pass one around a
    scripted model; ``None`` means the real service, built at startup.
    """
    app = FastAPI(title="Meditation corpus API", version="0.1.0", lifespan=lifespan)
    register_corpus_routes(app, database, retrievers, answer_service)
    return app


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Runs once around the app's whole life: the code before ``yield`` at startup,
    the code after it at shutdown. Requests are served while it sits at ``yield``.
    """
    if app.state.retrievers is None:
        # The API opts in to the query cache, kept in the app's own database so it
        # survives restarts. Scripts and evals build engines without one.
        database = app.state.database or get_database()
        cache = QueryEmbeddingStore(
            database,
            public_limit=1000 if app.state.limits.settings.web_origin else None,
        )
        settings = SuttaMapSettings()
        # An explicit false disables the optional index even on a prepared database.
        if "cards_enabled" not in settings.model_fields_set or settings.cards_enabled:
            settings.cards_enabled = description_index_ready(
                database, settings.description_collection
            )
        engine = RetrievalEngine(
            query_cache=cache, voyage_bucket=TokenBucket(app.state.limits.settings.voyage_rpm)
        )
        retrievers = default_retrievers(engine, suttamap=settings)
        # The blurb-only control belongs to the evaluation harness.
        retrievers.pop("sutta_cards_v0", None)
        app.state.retrievers = question_strategy_registry(engine, database, retrievers, settings)
    if app.state.answer_service is None:
        app.state.answer_service = GroundedAnswerService()
    try:
        yield
    finally:
        # The SDK batches public observations. Never block Ask on a per-turn flush.
        if get_langfuse_tracer.cache_info().currsize:
            get_langfuse_tracer().flush()


def register_corpus_routes(
    app: FastAPI,
    database: Database | None = None,
    retrievers: Mapping[str, Retriever] | None = None,
    answer_service: GroundedAnswerService | None = None,
) -> None:
    """Serve the same corpus API and reader assets in either entry point."""
    settings = APISettings()
    app.state.limits = Limits(settings)
    # Added before CORS, so it sits inside it: even a crash keeps the CORS headers.
    app.add_middleware(UnexpectedErrors)
    if settings.web_origin:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[settings.web_origin],
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type"],
            expose_headers=["Retry-After"],
        )

    @app.get("/healthz")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.exception_handler(SemanticUnavailableError)
    async def busy(request: Request, exc: SemanticUnavailableError) -> JSONResponse:
        return JSONResponse(
            {"detail": f"Semantic search is busy. Try again in {exc.retry_after} seconds."},
            status_code=503,
            headers={"Retry-After": str(exc.retry_after)},
        )

    app.state.database = database
    app.state.retrievers = retrievers
    app.state.answer_service = answer_service
    for module in (answer, chat, documents, playground, retrieve, strategies, status):
        app.include_router(module.router, dependencies=[Depends(check_request)])
    if (WORKBENCH_DIR / "index.html").is_file():
        app.mount("/workbench", StaticFiles(directory=WORKBENCH_DIR, html=True), name="workbench")


app = create_app()
