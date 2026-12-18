"""Stateless chat. Each NDJSON stream ends with one done or error event."""

import json
import logging
from collections.abc import AsyncIterator
from dataclasses import asdict
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, StringConstraints, field_validator

from agent.nodes import AgentDeps
from agent.state import AgentState
from api.limits import LimitsDep
from retrieval.query import degraded

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/v1", tags=["chat"])


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class ChatRequest(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
    history: list[ChatMessage] = Field(default_factory=list, max_length=6)

    @field_validator("history")
    @classmethod
    def bound_history(cls, history: list[ChatMessage]) -> list[ChatMessage]:
        if sum(len(m.content) for m in history) > 8000:
            raise ValueError("History exceeds 8000 characters")
        return history


def get_agent_deps(request: Request) -> AgentDeps:
    """Share model clients and retrievers, never conversation state."""
    from agent.service import build_default_deps

    try:
        state = request.app.state
        if not hasattr(state, "agent"):
            state.agent = build_default_deps(dict(state.retrievers))
        return state.agent
    except Exception as exc:
        logger.exception("Could not initialize chat")
        raise HTTPException(503, "Chat is unavailable. Check the agent configuration.") from exc


def debug_summary(state: AgentState) -> dict[str, Any]:
    """Pure helper: loop facts for the per-turn debug expander."""
    return {
        "intent": state.interpreted.intent if state.interpreted else None,
        "queries": state.interpreted.queries if state.interpreted else [],
        "strategy_hint": state.interpreted.strategy_hint if state.interpreted else None,
        "sufficient": state.grade.sufficient if state.grade else None,
        "missing_info": state.grade.missing_info if state.grade else None,
        "iterations": state.iterations,
        "outcome": state.outcome,
        "chunks": len(state.retrieved),
    }


async def events(request: ChatRequest, deps: AgentDeps) -> AsyncIterator[str]:
    from agent.service import stream_turn

    history = [item.model_dump() for item in request.history]
    try:
        async for item in stream_turn(request.message, history, deps):
            if isinstance(item, str):
                event = {"type": "delta", "text": item}
            else:
                event = {
                    "type": "done",
                    "degraded": degraded(),
                    "text": item.text,
                    "outcome": item.outcome,
                    "citations": [asdict(c) for c in item.citations],
                    "debug": debug_summary(item.state),
                    "trace_url": item.trace_url,
                }
            yield json.dumps(event, ensure_ascii=False) + "\n"
    except Exception:
        # The stream's HTTP headers have already been sent. Keep provider details server-side.
        logger.exception("Chat turn failed")
        yield '{"type":"error"}\n'


@router.post("/chat", response_class=StreamingResponse)
def chat(
    request: ChatRequest, limits: LimitsDep, deps: Annotated[AgentDeps, Depends(get_agent_deps)]
):
    """Send a question and up to six prior messages. Read NDJSON deltas until done or error."""
    limits.reserve_turn()
    return StreamingResponse(
        events(request, deps),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
