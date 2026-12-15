"""Search the corpus with the method the client names.

``POST /v1/retrieve`` takes a question, a strategy name and ``k``, and returns the
top ``k`` chunks, best first.
"""

from fastapi import APIRouter, HTTPException

from api.deps import RetrieversDep
from api.schemas import RetrievedChunk, RetrieveRequest, RetrieveResponse

router = APIRouter(prefix="/v1/retrieve", tags=["retrieval"])


@router.post("", response_model=RetrieveResponse)
def retrieve(request: RetrieveRequest, retrievers: RetrieversDep) -> RetrieveResponse:
    retriever = retrievers.get(request.strategy)
    if retriever is None:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown strategy {request.strategy!r}. Valid strategies: {', '.join(sorted(retrievers))}",
        )
    results = retriever.retrieve(request.question, k=request.k)
    return RetrieveResponse(
        strategy=request.strategy,
        items=[RetrievedChunk.from_result(result) for result in results],
    )
