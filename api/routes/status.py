"""Cheap liveness probe and a separate corpus summary."""

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import load_only

from api.deps import SessionDep
from api.schemas import DocumentSummary
from db.schema import Document

router = APIRouter()


class Stats(BaseModel):
    by_status: dict[str, int]
    by_type: dict[str, int]
    by_category: dict[str, int]
    recent: list[DocumentSummary]


@router.get("/v1/stats")
def stats(session: SessionDep) -> Stats:
    def counts(field: str) -> dict[str, int]:
        value = func.coalesce(Document.doc_metadata[field].as_string(), "unspecified")
        return {name: n for name, n in session.execute(select(value, func.count()).group_by(value))}

    statuses = session.execute(select(Document.status, func.count()).group_by(Document.status))
    recent = session.scalars(
        select(Document)
        .options(load_only(Document.id, Document.title, Document.doc_metadata, Document.status))
        .order_by(Document.created_at.desc(), Document.id.desc())
        .limit(5)
    )
    return Stats(
        by_status={key.value: n for key, n in statuses},
        by_type=counts("type"),
        by_category=counts("category"),
        recent=[DocumentSummary.from_row(d) for d in recent],
    )
