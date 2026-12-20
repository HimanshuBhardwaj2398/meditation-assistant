"""The search strategies this API runs, and what each one's score means.

The list comes from the same retriever dict ``POST /v1/retrieve`` looks names up
in, so a strategy added to the registry shows up here without a change.
"""

from fastapi import APIRouter

from api.deps import RetrieversDep
from api.schemas import ASK_METHODS, StrategyList, StrategyOut

router = APIRouter(prefix="/v1/strategies", tags=["retrieval"])


@router.get("", response_model=StrategyList)
def list_strategies(retrievers: RetrieversDep) -> StrategyList:
    # score_meaning is not part of the Retriever protocol, so a retriever that
    # does not say what its score means is listed with null.
    items = [
        StrategyOut(name=name, score_meaning=getattr(retrievers[name], "score_meaning", None))
        for name in sorted(retrievers)
    ]
    return StrategyList(
        items=items, ask_methods=[name for name in ASK_METHODS if name in retrievers]
    )
