"""Curated YAML -> the map's tables. Flushes only: the caller owns the transaction."""

from __future__ import annotations

from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from core.exceptions import SuttaMapError
from db.schema import MapNeed, MapSource, NeedSutta
from suttamap.curated import CuratedData


def load_curated_tables(session: Session, data: CuratedData) -> dict[str, int]:
    """Make the sources, needs and guidance tables match the curated data exactly."""
    for source in data.sources:
        session.merge(MapSource(**source.model_dump()))
    session.execute(delete(NeedSutta))
    session.execute(delete(MapNeed))
    session.flush()
    session.add_all(MapNeed(**need.model_dump()) for need in data.needs)
    session.flush()
    session.add_all(
        NeedSutta(
            need_slug=g.need,
            sutta_uid=g.sutta_uid,
            role=g.role,
            source_id=g.source_id,
            note=g.note,
            position=i,
        )
        for i, g in enumerate(data.guidance)
    )
    keep = [s.id for s in data.sources]
    try:
        session.execute(delete(MapSource).where(MapSource.id.not_in(keep)))
        session.flush()
    except IntegrityError as exc:
        raise SuttaMapError(
            "a source removed from sources.yaml is still cited by suttamap_links; "
            "rebuild the links (python -m suttamap.build links) first"
        ) from exc
    return {"sources": len(data.sources), "needs": len(data.needs), "guidance": len(data.guidance)}
