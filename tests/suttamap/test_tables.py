from sqlalchemy import func, select

from config.settings import DatabaseSettings
from db.database import Database
from db.schema import Base, MapNeed, MapSource, NeedSutta
from suttamap.curated import CuratedData, GuidanceEntry, Need, Source
from suttamap.tables import load_curated_tables
from tests import sqlite_compat

sqlite_compat.install()

CANON = Source(
    id="canon",
    name="Canon",
    url="https://suttacentral.net",
    licence="CC0",
    side="map",
    storage="text_ok",
)
OLD = Source(
    id="old",
    name="Old",
    url="https://old.example",
    licence="CC0",
    side="map",
    storage="text_ok",
)


def need(slug):
    return Need(slug=slug, label=slug, description=slug, canonical_terms=[slug])


def guide(slug, uid):
    return GuidanceEntry(need=slug, sutta_uid=uid, role="core", source_id="canon", quote="q")


def make_db(tmp_path):
    db = Database(DatabaseSettings(url=f"sqlite:///{tmp_path / 'map.db'}"))
    Base.metadata.create_all(db.engine)
    return db


def count(session, model):
    return session.scalar(select(func.count()).select_from(model))


def test_load_is_idempotent_and_keeps_yaml_order(tmp_path):
    db = make_db(tmp_path)
    data = CuratedData(
        sources=[CANON],
        needs=[need("restlessness")],
        guidance=[guide("restlessness", "sn46.51"), guide("restlessness", "an9.3")],
    )
    for _ in range(2):
        with db.session_scope() as s:
            assert load_curated_tables(s, data) == {"sources": 1, "needs": 1, "guidance": 2}
    with db.session_scope() as s:
        rows = s.scalars(select(NeedSutta).order_by(NeedSutta.position)).all()
        assert [r.sutta_uid for r in rows] == ["sn46.51", "an9.3"]


def test_removed_entries_disappear(tmp_path):
    db = make_db(tmp_path)
    with db.session_scope() as s:
        load_curated_tables(
            s,
            CuratedData(
                sources=[CANON, OLD],
                needs=[need("a"), need("b")],
                guidance=[guide("a", "mn20")],
            ),
        )
    with db.session_scope() as s:
        load_curated_tables(s, CuratedData(sources=[CANON], needs=[need("b")]))
    with db.session_scope() as s:
        assert [n.slug for n in s.scalars(select(MapNeed))] == ["b"]
        assert count(s, NeedSutta) == 0
        assert [x.id for x in s.scalars(select(MapSource))] == ["canon"]
