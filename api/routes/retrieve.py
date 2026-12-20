"""Search the corpus with the method the client names.

``POST /v1/retrieve`` takes a question, a strategy name and ``k``, and returns the
top ``k`` chunks, best first.
"""

from fastapi import APIRouter
from fastapi.exceptions import RequestValidationError

from api.deps import RetrieversDep
from api.limits import LimitsDep
from api.schemas import RetrievedChunk, RetrieveRequest, RetrieveResponse
from retrieval.query import degraded

router = APIRouter(prefix="/v1/retrieve", tags=["retrieval"])


@router.post("", response_model=RetrieveResponse)
def retrieve(
    request: RetrieveRequest, retrievers: RetrieversDep, limits: LimitsDep
) -> RetrieveResponse:
    retriever = retrievers.get(request.strategy)
    if retriever is None:
        raise RequestValidationError(
            [
                {
                    "loc": ["body", "strategy"],
                    "msg": f"Unknown strategy '{request.strategy}'. Valid names: {', '.join(sorted(retrievers.keys()))}",
                    "type": "unknown_strategy",
                }
            ]
        )
    if request.strategy == "sutta_map":
        limits.reserve_turn()
    results = retriever.retrieve(request.question, k=request.k)
    return RetrieveResponse(
        strategy=request.strategy,
        degraded=degraded(),
        items=[RetrievedChunk.from_result(result) for result in results],
    )
