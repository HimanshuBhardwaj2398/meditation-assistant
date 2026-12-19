import json
from uuid import uuid4

from sqlalchemy import text

from config.settings import DatabaseSettings
from db.database import Database
from db.schema import (
    Base,
    Chunk,
    Document,
    DocumentStatus,
    MapNeed,
    MapSource,
    NeedSutta,
    SuttaCard,
    SuttaDescription,
    SuttaLink,
)
from suttamap.embed import text_md5
from suttamap.store import CARD_TABLES, PgSuttaMapStore, _or_query, description_index_ready
from tests import sqlite_compat

sqlite_compat.install()


def seed(session):
    session.add(
        MapSource(id="canon", name="c", url="u", licence="CC0", side="map", storage="text_ok")
    )
    for slug in ("restlessness", "doubt"):
        session.add(
            MapNeed(
                slug=slug,
                label=slug,
                description=slug,
                example_phrasings=[f"{slug} example"],
                canonical_terms=[slug],
            )
        )
    session.flush()
    rows = [
        ("doubt", "mn47", "core", 0),
        ("restlessness", "an9.3", "supporting", 1),
        ("restlessness", "sn46.51", "core", 2),
        ("restlessness", "sn54.9", "caution", 3),
    ]
    for need, uid, role, pos in rows:
        session.add(
            NeedSutta(
                need_slug=need, sutta_uid=uid, role=role, source_id="canon", note="", position=pos
            )
        )
    session.add_all(
        [
            SuttaLink(src_uid="dn22", dst_uid="mn10", kind="parallel"),
            SuttaLink(src_uid="mn10", dst_uid="mn118", kind="next_step"),
            SuttaLink(src_uid="mn1", dst_uid="mn10", kind="next_step"),
        ]
    )
    for i, uid in enumerate(["mn10", "sn46.51"], start=1):
        session.add(Document(id=i, title=uid, status=DocumentStatus.COMPLETED))
    session.flush()
    session.add(SuttaCard(uid="mn10", document_id=1, card_text="mn10"))
    session.add(SuttaCard(uid="sn46.51", document_id=2, card_text="sn46.51"))
    session.add(SuttaCard(uid="dn33", document_id=None, card_text="not ingested"))


def store_on(tmp_path):
    db = Database(DatabaseSettings(url=f"sqlite:///{tmp_path / 's.db'}"))
    Base.metadata.create_all(db.engine)
    with db.session_scope() as s:
        seed(s)
    return PgSuttaMapStore("sutta_cards", "buddhist_texts", session_scope=db.session_scope)


def test_needs_come_back_as_models_with_their_phrasings_and_terms(tmp_path):
    needs = store_on(tmp_path).needs()
    assert [n.slug for n in needs] == ["doubt", "restlessness"]
    assert needs[0].example_phrasings == ["doubt example"]
    assert needs[0].canonical_terms == ["doubt"]


def test_guidance_orders_by_role_then_need_then_position_and_skips_cautions(tmp_path):
    hits = store_on(tmp_path).guidance_for(["restlessness", "doubt"])
    assert [(h.need, h.sutta_uid, h.role) for h in hits] == [
        ("restlessness", "sn46.51", "core"),
        ("doubt", "mn47", "core"),
        ("restlessness", "an9.3", "supporting"),
    ]
    assert hits[0].source_id == "canon"


def test_guidance_for_no_needs_is_empty(tmp_path):
    assert store_on(tmp_path).guidance_for([]) == []


def test_linked_reads_symmetric_kinds_both_ways_but_next_step_forward_only(tmp_path):
    links = store_on(tmp_path).linked(["mn10"])
    assert {(link.src_uid, link.dst_uid, link.kind) for link in links} == {
        ("dn22", "mn10", "parallel"),
        ("mn10", "mn118", "next_step"),
    }


def test_uid_and_document_lookups_skip_unknown_and_uningested_suttas(tmp_path):
    store = store_on(tmp_path)
    assert store.documents_for(["mn10", "dn33", "nope"]) == {"mn10": 1}
    assert store.uids_for_documents([2, 99]) == {2: "sn46.51"}
    assert store.documents_for([]) == {} and store.uids_for_documents([]) == {}


def test_the_store_searches_only_known_card_tables():
    assert set(CARD_TABLES) == {"suttamap_cards", "suttamap_descriptions"}
    try:
        PgSuttaMapStore("sutta_cards", "buddhist_texts", card_table="users; DROP TABLE x")
    except ValueError as exc:
        assert "card table" in str(exc)
    else:
        raise AssertionError("an unknown card table must be refused")


def test_the_store_names_its_card_collection():
    assert PgSuttaMapStore("sutta_cards_v1", "buddhist_texts").card_collection == "sutta_cards_v1"


def test_the_keyword_query_ors_terms_and_strips_search_syntax():
    assert _or_query(["sloth and torpor", '"drowsy"', "-lazy", " "]) == (
        "sloth and torpor OR drowsy OR lazy"
    )
    assert _or_query([]) == ""


# --- Postgres only -----------------------------------------------------------


def _vector_row(session, collection_uuid, vector, metadata):
    session.execute(
        text(
            "INSERT INTO langchain_pg_embedding (uuid, collection_id, embedding, document, "
            "cmetadata) VALUES (:id, :c, CAST(:v AS vector), 'x', CAST(:m AS jsonb))"
        ),
        {"id": str(uuid4()), "c": collection_uuid, "v": str(vector), "m": json.dumps(metadata)},
    )


def test_card_searches_and_best_chunks_on_postgres(pg):
    cards_uuid, chunks_uuid = str(uuid4()), str(uuid4())
    with pg.session_scope() as s:
        s.execute(
            text(
                "INSERT INTO langchain_pg_collection (uuid, name) "
                "VALUES (:a, 'sutta_cards'), (:b, 'buddhist_texts')"
            ),
            {"a": cards_uuid, "b": chunks_uuid},
        )
        for i, uid in enumerate(["mn10", "sn46.51"], start=1):
            s.add(Document(id=i, title=uid, status=DocumentStatus.COMPLETED))
        s.flush()
        s.add(SuttaCard(uid="mn10", document_id=1, card_text="Mindfulness meditation establishing"))
        s.add(
            SuttaCard(uid="sn46.51", document_id=2, card_text="Fuel for restlessness and remorse")
        )
        for n, (doc, vec) in enumerate([(1, [1, 0, 0]), (1, [0.9, 0.1, 0]), (2, [0, 1, 0])]):
            s.add(Chunk(uuid=f"c{n}", document_id=doc, chunk_text=f"chunk {n}", chunk_index=n))
            s.flush()
            _vector_row(s, chunks_uuid, vec, {"uuid": f"c{n}", "document_id": doc})
        _vector_row(s, cards_uuid, [1, 0, 0], {"uid": "mn10", "kind": "sutta_card"})
        _vector_row(s, cards_uuid, [0, 1, 0], {"uid": "sn46.51", "kind": "sutta_card"})

    store = PgSuttaMapStore("sutta_cards", "buddhist_texts")
    assert store.card_vector_search([0, 1, 0], k=2) == ["sn46.51", "mn10"]
    assert store.card_keyword_search(["restlessness", "nonexistentword"], k=5) == ["sn46.51"]
    assert store.card_keyword_search(["   "], k=5) == []
    best = store.best_chunks([1, 0, 0], [1, 2], per_document=1)
    assert [(r.chunk_uuid, r.document_id, r.source_title) for r in best] == [
        ("c0", 1, "mn10"),
        ("c2", 2, "sn46.51"),
    ]
    assert best[0].score is not None and best[0].score < best[1].score
    assert store.best_chunks([1, 0, 0], [], per_document=1) == []


def test_description_keyword_search_on_postgres(pg):
    with pg.session_scope() as s:
        s.add(Document(id=1, title="sn46.51", status=DocumentStatus.COMPLETED))
        s.flush()
        s.add(SuttaCard(uid="sn46.51", document_id=1, card_text="Food"))
        s.add(SuttaCard(uid="mn10", document_id=None, card_text="Satipatthana"))
        s.flush()
        s.add(
            SuttaDescription(
                uid="sn46.51",
                fields={"gist": "g"},
                card_text="Food. Helps with: my mind keeps jumping around when I sit",
                model_version="t",
            )
        )
    cards = PgSuttaMapStore("sutta_cards", "buddhist_texts")
    described = PgSuttaMapStore(
        "sutta_cards_v1", "buddhist_texts", card_table="suttamap_descriptions"
    )
    words = ["my", "mind", "keeps", "jumping"]
    assert cards.card_keyword_search(words, k=5) == []
    assert described.card_keyword_search(words, k=5) == ["sn46.51"]


def test_api_requires_a_complete_current_description_index(pg):
    collection = "test_descriptions"
    cid = str(uuid4())
    assert not description_index_ready(pg, collection)
    with pg.session_scope() as s:
        s.execute(
            text("INSERT INTO langchain_pg_collection (uuid, name) VALUES (:id, :name)"),
            {"id": cid, "name": collection},
        )
        s.add(Document(id=1, title="mn10", status=DocumentStatus.COMPLETED))
        s.flush()
        s.add(SuttaCard(uid="mn10", document_id=1, card_text="Mindfulness"))
        s.flush()
        s.add(SuttaDescription(uid="mn10", fields={}, card_text="Mindfulness", model_version="t"))
    assert not description_index_ready(pg, collection)
    with pg.session_scope() as s:
        _vector_row(s, cid, [1, 0], {"uid": "mn10", "text_md5": text_md5("Mindfulness")})
    assert description_index_ready(pg, collection)
    with pg.session_scope() as s:
        s.execute(text("UPDATE suttamap_descriptions SET card_text = 'Changed'"))
    assert not description_index_ready(pg, collection)
