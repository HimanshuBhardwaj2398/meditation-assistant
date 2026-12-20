"""Plain RAG: ``POST /v1/answer`` selects passages and writes a cited answer.

The route is thin on purpose. How to answer lives in ``GroundedAnswerService``
(``retrieval/answering.py``); this file only checks input, connects search to the
service, and shapes the reply into the public contract (``AnswerOut``).

Two ways a question can fall outside the texts, handled in two places:

- Search finds nothing. Code can see that, so the route answers ``NOT_COVERED``
  itself and never calls the model.
- Search finds passages, but none is about the question. Only the model can judge
  that; the service's system prompt tells it to say the evidence is insufficient.
"""

import logging

from fastapi import APIRouter, HTTPException

from api.deps import AnswerServiceDep, RetrieversDep
from api.limits import LimitsDep
from api.schemas import AnswerOut, AnswerRequest, CitationOut, RetrievedChunk
from retrieval.query import degraded, fallback_wait
from retrieval.registry import question_strategy
from retrieval.sutta_lookup import unspecified_step
from suttamap.titles import references

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/v1/answer", tags=["answer"])

NOT_COVERED = (
    "I couldn't find passages in the texts that address this question, "
    "so I can't answer it from them."
)


@router.post("", response_model=AnswerOut)
def answer(
    request: AnswerRequest, retrievers: RetrieversDep, service: AnswerServiceDep, limits: LimitsDep
) -> AnswerOut:
    strategy = question_strategy(request.question, retrievers) or "hybrid"
    if (
        "sutta_lookup" in retrievers
        and strategy != "sutta_lookup"
        and unspecified_step(request.question)
    ):
        return AnswerOut(
            question=request.question,
            answer="Which text or practice do you mean? Include its title or ID and the step number.",
            citations=[],
            passages=[],
        )
    results = retrievers[strategy].retrieve(request.question, k=request.k)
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
        message = NOT_COVERED
        if strategy == "sutta_lookup":
            message = (
                "I found several possible texts. Please specify one discourse ID, such as MN 10."
                if len(references(request.question)) > 1
                else "I couldn't locate that text or section. Please check the discourse ID and section heading."
            )
        return AnswerOut(question=request.question, answer=message, citations=[], passages=[])

    # Charged here, not on arrival: the daily cap protects model calls, and the two
    # replies above never make one.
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
    return AnswerOut(
        question=request.question,
        answer=generated.answer,
        citations=citations,
        passages=passages,
        degraded=degraded(),
    )
