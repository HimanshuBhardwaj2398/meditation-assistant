"""Plain RAG: ``POST /v1/answer`` searches with hybrid and writes a cited answer.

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
from api.schemas import AnswerOut, AnswerRequest, CitationOut, RetrievedChunk

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/v1/answer", tags=["answer"])

# The public answer endpoint has one search method, so its contract stays stable.
# The playground is where strategies are compared.
STRATEGY = "hybrid"

NOT_COVERED = (
    "I couldn't find passages in the texts that address this question, "
    "so I can't answer it from them."
)


@router.post("", response_model=AnswerOut)
def answer(
    request: AnswerRequest, retrievers: RetrieversDep, service: AnswerServiceDep
) -> AnswerOut:
    results = retrievers[STRATEGY].retrieve(request.question, k=request.k)
    passages = [RetrievedChunk.from_result(result) for result in results]
    if not results:
        return AnswerOut(question=request.question, answer=NOT_COVERED, citations=[], passages=[])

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
    )
