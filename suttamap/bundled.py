"""Run the curated map over the passage index without separate card tables."""

from functools import cached_property

from sqlalchemy import select

from config.settings import VectorSettings
from db.database import Database
from db.schema import Document, DocumentStatus
from suttamap.curated import CuratedData, Need, load_curated
from suttamap.store import ROLE_ORDER, GuidanceHit, PgSuttaMapStore
from suttamap.titles import DATA, normalize, titles


class BundledMapStore(PgSuttaMapStore):
    def __init__(self, database: Database):
        super().__init__("bundled", VectorSettings().collection_name, database.session_scope)

    @property
    def card_table(self) -> str:
        return "titles.jsonl"

    @cached_property
    def curated(self) -> CuratedData:
        return load_curated(DATA)

    def needs(self) -> list[Need]:
        return self.curated.needs

    def guidance_for(self, needs: list[str]) -> list[GuidanceHit]:
        hits = [
            GuidanceHit(g.need, g.sutta_uid, g.role, g.source_id)
            for g in self.curated.guidance
            if g.need in needs and g.role in ROLE_ORDER
        ]
        return sorted(hits, key=lambda h: (ROLE_ORDER[h.role], needs.index(h.need)))

    def documents_for(self, uids: list[str]) -> dict[str, int]:
        uid = Document.doc_metadata["uid"].as_string()
        with self._session() as s:
            rows = s.execute(
                select(uid, Document.id)
                .where(Document.status == DocumentStatus.COMPLETED, uid.in_(uids))
                .order_by(Document.id.desc())
            )
            return {u: int(d) for u, d in rows}

    def uids_for_documents(self, document_ids: list[int]) -> dict[int, str]:
        uid = Document.doc_metadata["uid"].as_string()
        with self._session() as s:
            rows = s.execute(select(Document.id, uid).where(Document.id.in_(document_ids)))
            return {int(d): u for d, u in rows if u}

    @cached_property
    def _names(self) -> dict[str, str]:
        return {u: normalize(" ".join(pair)) for u, pair in titles().items()}

    def card_keyword_search(self, terms: list[str], k: int) -> list[str]:
        keywords = {normalize(term) for term in terms if len(term) >= 3}
        scores = {uid: sum(t in name for t in keywords) for uid, name in self._names.items()}
        return sorted((u for u in scores if scores[u]), key=lambda u: -scores[u])[:k]
