"""Request-local Ask events. No user input or provider messages belong in this contract."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from time import perf_counter
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from observability.langfuse import current_step, get_langfuse_tracer, metadata_only


class Step(BaseModel):
    id: int
    parent_id: int | None = None
    kind: str
    status: Literal["started", "ok", "failed", "fallback"] = "started"
    reason: str | None = None
    count: int | None = None
    duration_ms: int = 0


class Execution(BaseModel):
    version: int = 1
    request_id: str = Field(default_factory=lambda: uuid4().hex)
    requested: str
    resolved: str | None = None
    outcome: str = "failed"
    duration_ms: int = 0
    steps: list[Step] = Field(default_factory=list)
    cited: list[int] = Field(default_factory=list)


Notify = Callable[[Step], None]
_active: ContextVar[tuple[Execution, Notify | None, int | None] | None] = ContextVar(
    "ask_execution", default=None
)


@contextmanager
def recording(run: Execution, notify: Notify | None = None) -> Iterator[None]:
    token = _active.set((run, notify, None))
    private = metadata_only.set(True)
    started = perf_counter()
    try:
        with get_langfuse_tracer().observe(
            name="ask.request", metadata={"request_id": run.request_id, "requested": run.requested}
        ) as root:
            try:
                yield
            finally:
                run.duration_ms = round((perf_counter() - started) * 1000)
                root.update(
                    level="ERROR" if run.outcome == "failed" else "DEFAULT",
                    metadata={
                        "resolved": run.resolved,
                        "outcome": run.outcome,
                        "cited": len(run.cited),
                        "fallback": any(s.status == "fallback" for s in run.steps),
                    },
                )
    finally:
        metadata_only.reset(private)
        _active.reset(token)


@contextmanager
def step(kind: str, *, existing_span: bool = False) -> Iterator[Step]:
    """Bridge execution boundaries to the UI and, when enabled, to Langfuse."""
    state = _active.get()
    if state is None:
        yield Step(id=0, kind=kind)
        return
    run, notify, parent = state
    item = Step(id=len(run.steps) + 1, parent_id=parent, kind=kind)
    run.steps.append(item)
    if notify:
        notify(item.model_copy())
    token = _active.set((run, notify, item.id))
    step_token = current_step.set(item.id)
    started = perf_counter()
    try:
        span = (
            nullcontext()
            if existing_span
            else get_langfuse_tracer().observe(name=f"ask.{kind}", metadata={"step_id": item.id})
        )
        with span as observation:
            try:
                yield item
                if item.status == "started":
                    item.status = "ok"
            except Exception:
                item.status = "failed"
                raise
            finally:
                item.duration_ms = round((perf_counter() - started) * 1000)
                if observation:
                    observation.update(
                        metadata={"status": item.status, "count": item.count, "reason": item.reason}
                    )
                if notify:
                    notify(item.model_copy())
    finally:
        current_step.reset(step_token)
        _active.reset(token)
