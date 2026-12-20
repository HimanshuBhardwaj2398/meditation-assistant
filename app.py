"""Serve the React workspace, FastAPI endpoints, and remaining Streamlit tools."""

from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from streamlit.starlette import App

from api.main import WORKBENCH_DIR, register_corpus_routes
from api.main import lifespan as corpus_lifespan

# LiteLLM reads provider keys from the environment, including on a direct /ask visit.
load_dotenv()

tools = App(Path(__file__).with_name("workspace_ui.py"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with corpus_lifespan(app), tools.lifespan()(app) as state:
        yield state


app = FastAPI(title="Meditation corpus API", version="0.1.0", lifespan=lifespan)


@app.get("/workbench", include_in_schema=False)
@app.get("/workbench/", include_in_schema=False)
@app.get("/workbench/index.html", include_in_schema=False)
def workbench_bookmark(request: Request) -> RedirectResponse:
    """Open old reader bookmarks in the workspace, preserving document selection."""
    return RedirectResponse(request.url.replace(path="/reader"))


def workspace() -> FileResponse:
    index = WORKBENCH_DIR / "index.html"
    if not index.is_file():
        raise HTTPException(
            status_code=503, detail="Run ./run_ui.sh to build and start the workspace."
        )
    return FileResponse(index, headers={"Cache-Control": "no-cache"})


for path in (
    "/",
    "/reader",
    "/ingest",
    "/library",
    "/queue",
    "/retrieval",
    "/guide",
    "/technical",
    "/releases",
    "/ask",
    "/chat",
    "/statistics",
    "/validation",
):
    app.add_api_route(path, workspace, include_in_schema=False)

register_corpus_routes(app)
app.mount("/tools", tools)
