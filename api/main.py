"""App factory for the corpus API.

Run against the database in ``.env`` (``DB_URL``)::

    poetry run uvicorn api.main:app --reload

Open /docs for Swagger. The React build in console/dist is served at /workbench/ when present.
"""

from collections.abc import Mapping
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from api.routes import chat, documents, playground, retrieve, strategies
from db.database import Database
from retrieval.base import Retriever

WORKBENCH_DIR = Path(__file__).resolve().parents[1] / "console" / "dist"


def create_app(
    database: Database | None = None,
    retrievers: Mapping[str, Retriever] | None = None,
) -> FastAPI:
    """Build the app.

    ``database`` is the injection seam: tests pass a SQLite-backed ``Database``;
    ``None`` means the process default from settings, resolved on the first
    request rather than at import, so importing this module never connects.

    ``retrievers`` is the same kind of seam for search: tests pass fakes keyed by
    strategy name; ``None`` means the real ones from ``retrieval/registry.py``.
    """
    app = FastAPI(title="Meditation corpus API", version="0.1.0")
    register_corpus_routes(app, database, retrievers)
    return app


def register_corpus_routes(
    app: FastAPI,
    database: Database | None = None,
    retrievers: Mapping[str, Retriever] | None = None,
) -> None:
    """Serve the same corpus API and reader assets in either entry point."""
    app.state.database = database
    app.state.retrievers = retrievers
    app.include_router(chat.router)
    app.include_router(documents.router)
    app.include_router(playground.router)
    app.include_router(retrieve.router)
    app.include_router(strategies.router)
    if (WORKBENCH_DIR / "index.html").is_file():
        app.mount("/workbench", StaticFiles(directory=WORKBENCH_DIR, html=True), name="workbench")


app = create_app()
