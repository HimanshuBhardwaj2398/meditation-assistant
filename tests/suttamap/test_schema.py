"""The map tables build on SQLite (tests only; Alembic owns real schemas)."""

from sqlalchemy import inspect

from config.settings import DatabaseSettings
from db.database import Database
from db.schema import Base, MapNeed, MapSource, NeedSutta, SuttaCard, SuttaLink
from tests import sqlite_compat

sqlite_compat.install()


def test_map_tables_exist_and_round_trip(tmp_path):
    db = Database(DatabaseSettings(url=f"sqlite:///{tmp_path / 'map.db'}"))
    Base.metadata.create_all(db.engine)
    names = set(inspect(db.engine).get_table_names())
    assert {
        "suttamap_sources",
        "suttamap_needs",
        "suttamap_need_suttas",
        "suttamap_cards",
        "suttamap_links",
    } <= names

    with db.session_scope() as s:
        s.add(
            MapSource(
                id="canon", name="Canon", url="u", licence="CC0", side="map", storage="text_ok"
            )
        )
        s.add(
            MapNeed(
                slug="restlessness",
                label="R",
                description="d",
                example_phrasings=["x"],
                canonical_terms=["uddhacca"],
            )
        )
        s.flush()
        s.add(
            NeedSutta(
                need_slug="restlessness",
                sutta_uid="sn46.51",
                role="core",
                source_id="canon",
                note="",
                position=0,
            )
        )
        s.add(SuttaCard(uid="sn46.51", title="Fuel", card_text="Fuel\n\nwhat feeds the hindrances"))
        s.add(SuttaLink(src_uid="mn10", dst_uid="dn22", kind="parallel", source_id="canon"))
    with db.session_scope() as s:
        card = s.get(SuttaCard, "sn46.51")
        assert card.card_level == "v0" and card.level is None
        assert s.get(MapNeed, "restlessness").canonical_terms == ["uddhacca"]
