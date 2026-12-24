"""Ask shares a single retrieval and generation path between JSON and progress streams."""

import json
import logging
import re

import anyio
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse

from api.deps import AnswerServiceDep, RetrieversDep
from api.limits import LimitsDep
from api.schemas import ASK_METHODS, AnswerOut, AnswerRequest, CitationOut, RetrievedChunk
from core.exceptions import SemanticUnavailableError
from observability.execution import Execution, Notify, Step, recording, step
from retrieval.query import degraded, fallback_wait
from retrieval.registry import question_strategy
from retrieval.small_talk import MORE_DETAIL, needs_detail, small_talk
from retrieval.sutta_lookup import unspecified_step
from suttamap.titles import references

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/v1/answer", tags=["answer"])

NOT_COVERED = (
    "I couldn't find passages in the texts that address this question, "
    "so I can't answer it from them."
)


@router.post(
    "", response_model=AnswerOut, responses={200: {"content": {"application/x-ndjson": {}}}}
)
def answer(
    request: AnswerRequest,
    retrievers: RetrieversDep,
    service: AnswerServiceDep,
    limits: LimitsDep,
    http: Request,
):
    """Default to JSON. Request application/x-ndjson for step events and a final done or error."""
    if request.strategy != "auto" and (
        request.strategy not in ASK_METHODS or request.strategy not in retrievers
    ):
        raise HTTPException(422, "Search method unavailable. Choose Auto or another method.")

    def execute(notify: Notify | None = None) -> AnswerOut | JSONResponse:
        run = Execution(requested=request.strategy)
        with recording(run, notify):
            try:
                reply = _answer(request, retrievers, service, limits, run)
                reply.execution = run
                return reply
            except SemanticUnavailableError as exc:
                error = HTTPException(
                    503,
                    "Semantic search is busy. Try again shortly.",
                    headers={"Retry-After": str(exc.retry_after)},
                )
            except HTTPException as exc:
                error = exc
            except (anyio.BrokenResourceError, anyio.ClosedResourceError):
                raise
            except Exception:
                logger.exception("Ask failed")
                error = HTTPException(500, "Could not complete the search. Please try again.")
            if error.status_code == 503 and str(error.detail).startswith("Daily"):
                run.outcome = "limited"
        return JSONResponse(
            {"detail": error.detail, "execution": run.model_dump()},
            status_code=error.status_code,
            headers=error.headers,
        )

    if http.headers.get("accept") != "application/x-ndjson":
        return execute()

    return _stream(execute)


def _stream(execute) -> StreamingResponse:
    async def events():
        # One worker owns the complete synchronous turn, including request-local context.
        send, receive = anyio.create_memory_object_stream[str](16)

        def emit(event):
            anyio.from_thread.run(send.send, json.dumps(event) + "\n")

        def notify(item: Step):
            emit({"type": "step", "step": item.model_dump()})

        def produce():
            try:
                result = execute(notify)
                if isinstance(result, JSONResponse):
                    emit(
                        {
                            "type": "error",
                            "status": result.status_code,
                            "retry_after": result.headers.get("retry-after"),
                            **json.loads(bytes(result.body)),
                        }
                    )
                else:
                    emit({"type": "done", "answer": result.model_dump(mode="json")})
            except (anyio.BrokenResourceError, anyio.ClosedResourceError):
                return

        async def worker():
            async with send:
                await anyio.to_thread.run_sync(produce)

        async with anyio.create_task_group() as tasks:
            tasks.start_soon(worker)
            async with receive:
                async for line in receive:
                    yield line

    return StreamingResponse(
        events(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


def _answer(
    request: AnswerRequest,
    retrievers: RetrieversDep,
    service: AnswerServiceDep,
    limits: LimitsDep,
    run: Execution,
) -> AnswerOut:
    with step("route") as route:
        if reply := small_talk(request.question):
            route.reason = "small_talk"
            run.outcome = "direct"
            return AnswerOut(question=request.question, answer=reply, citations=[], passages=[])
        automatic = request.strategy == "auto"
        strategy = (
            (question_strategy(request.question, retrievers) or "hybrid")
            if automatic
            else request.strategy
        )
        if strategy == "sutta_lookup" and len(references(request.question)) != 1:
            route.reason = "one_text_required"
            run.outcome = "clarification"
            return AnswerOut(
                question=request.question,
                answer="Please specify one discourse ID, such as MN 10.",
                citations=[],
                passages=[],
            )
        if needs_detail(request.question):
            route.reason = "one_word"
            run.outcome = "direct"
            return AnswerOut(
                question=request.question, answer=MORE_DETAIL, citations=[], passages=[]
            )
        if (
            "sutta_lookup" in retrievers
            and strategy != "sutta_lookup"
            and unspecified_step(request.question)
        ):
            route.reason = "missing_step_reference"
            run.outcome = "clarification"
            return AnswerOut(
                question=request.question,
                answer="Which text or practice do you mean? Include its title or ID and the step number.",
                citations=[],
                passages=[],
            )
        run.resolved = strategy
        route.reason = (
            {"sutta_lookup": "named_text", "three_part": "broad_question", "hybrid": "topic"}[
                strategy
            ]
            if automatic
            else "user_selected"
        )

    if strategy == "sutta_map":
        limits.reserve_turn()
    with step("retrieve") as search:
        results = retrievers[strategy].retrieve(request.question, k=request.k)
        search.count = len(results)
        if degraded():
            search.status = "fallback"
    passages = [RetrievedChunk.from_result(result) for result in results]
    if not results:
        wait = fallback_wait()
        if wait is not None:
            # Keyword search alone needs every word of the question, so finding nothing
            # says nothing about the texts. Ask the visitor to retry rather than claim it.
            raise HTTPException(
                503,
                "Semantic search is busy, and a keyword search found nothing. "
                f"Try again in {wait} seconds.",
                headers={"Retry-After": str(wait)},
            )
        run.outcome = "empty"
        message = NOT_COVERED
        if strategy == "sutta_lookup":
            message = "I couldn't locate that text or section. Please check the discourse ID and section heading."
        return AnswerOut(question=request.question, answer=message, citations=[], passages=[])

    # SuttaMap already reserved the turn before its classifier ran.
    if strategy != "sutta_map":
        limits.reserve_turn()
    try:
        generated = service.answer(request.question, results)
    except Exception:
        # The model provider failed: not the client's fault, and maybe temporary.
        # Its message can name the provider or a key, so it stays in the log.
        logger.exception("Answer generation failed")
        raise HTTPException(503, "Couldn't write an answer right now. Try again in a minute.")

    # The service numbers citations in the order it was given the results, so the
    # nth citation belongs to the nth result. zip() pairs them to recover each uid.
    with step("citations") as check:
        citations = [
            CitationOut(
                number=number,
                chunk_uuid=cited.chunk_uuid,
                document_id=cited.document_id,
                uid=result.metadata.get("uid"),
                title=cited.source_title,
                header_path=cited.header_path,
                excerpt=cited.excerpt,
            )
            for number, (cited, result) in enumerate(zip(generated.citations, results), start=1)
        ]
        labels = set(re.findall(r"\[([0-9]+)\](?!\()", generated.answer))
        run.cited = [c.number for c in citations if str(c.number) in labels]
        check.count = len(run.cited)
    run.outcome = "answer"
    return AnswerOut(
        question=request.question,
        answer=generated.answer,
        citations=citations,
        passages=passages,
        degraded=degraded(),
    )
