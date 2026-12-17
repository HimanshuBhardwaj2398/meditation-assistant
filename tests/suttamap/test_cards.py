from sqlalchemy import select

from config.settings import DatabaseSettings
from db.database import Database
from db.schema import Base, SuttaCard
from evals.corpus import CorpusManifest, ManifestDoc
from suttamap.cards import (
    Blurb,
    build_v0_cards,
    card_text,
    corpus_suttas,
    fetch_blurbs,
    load_blurbs,
    parent_uid,
    parse_suttaplex,
    save_blurbs,
    upsert_v0_cards,
)
from tests import sqlite_compat

sqlite_compat.install()


def leaf(uid, title="T", blurb="<p>A  blurb.</p>", difficulty=None):
    return {
        "uid": uid,
        "type": "leaf",
        "translated_title": title,
        "original_title": "P",
        "blurb": blurb,
        "difficulty": difficulty,
    }


def test_parent_uid():
    assert parent_uid("sn46.51") == "sn46"
    assert parent_uid("an1.1-10") == "an1"
    assert parent_uid("mn10") == "mn"
    assert parent_uid("dhp1-20") == "dhp"


def test_parse_keeps_leaves_cleans_text_and_reads_difficulty():
    entries = [
        {"uid": "sn46", "type": "branch"},
        leaf("sn46.51"),
        leaf("mn10", difficulty={"name": "intermediate", "level": 2}),
    ]
    parsed = parse_suttaplex(entries)
    assert set(parsed) == {"sn46.51", "mn10"}
    assert parsed["sn46.51"].blurb == "A blurb."
    assert parsed["sn46.51"].level is None
    assert parsed["mn10"].level == "intermediate"


def test_fetch_groups_by_parent_and_falls_back_per_uid():
    calls = []

    def fetch(url):
        calls.append(url.rsplit("/", 1)[1])
        if url.endswith("/sn46"):
            return [leaf("sn46.51"), leaf("sn46.52")]
        if url.endswith("/iti1"):
            return [leaf("iti1")]
        return []

    blurbs = fetch_blurbs(["sn46.51", "iti1"], fetch_json=fetch, pause=0, sleep=lambda s: None)
    assert set(blurbs) == {"sn46.51", "iti1"}
    assert calls == ["iti", "sn46", "iti1"]  # parents first, then the one miss on its own


def test_fetch_survives_a_failing_request():
    def fetch(url):
        raise RuntimeError("502")

    assert fetch_blurbs(["mn10"], fetch_json=fetch, pause=0, sleep=lambda s: None) == {}


def test_card_text_and_build():
    assert card_text("Fuel", "Āhāra", "What feeds them.") == "Fuel / Āhāra\n\nWhat feeds them."
    assert card_text("Fuel", None, None) == "Fuel"
    corpus = {"sn46.51": (7, "SN 46.51 Fuel"), "mn999": (8, "Lost Sutta")}
    cards = build_v0_cards(
        corpus, {"sn46.51": Blurb("sn46.51", "Fuel", "Āhāra", "What feeds them.", None)}
    )
    by_uid = {c.uid: c for c in cards}
    assert by_uid["sn46.51"].card_text == "Fuel / Āhāra\n\nWhat feeds them."
    assert by_uid["mn999"].title == "Lost Sutta" and by_uid["mn999"].blurb is None
    assert all(c.card_level == "v0" for c in cards)


def test_blurb_snapshot_round_trips(tmp_path):
    blurbs = {"mn10": Blurb("mn10", "Mindfulness", "Satipaṭṭhāna", "b", "intermediate")}
    save_blurbs(blurbs, tmp_path / "b.json")
    assert load_blurbs(tmp_path / "b.json") == blurbs


def test_corpus_suttas_prefers_the_lowest_document_id():
    docs = [
        ManifestDoc(document_id=9, title="b", sutta_uid="mn10", chunk_count=1, chunk_md5="x"),
        ManifestDoc(document_id=3, title="a", sutta_uid="mn10", chunk_count=1, chunk_md5="y"),
        ManifestDoc(document_id=4, title="pdf", sutta_uid=None, chunk_count=1, chunk_md5="z"),
    ]
    manifest = CorpusManifest(version="t", created_at="t", total_chunks=3, documents=docs)
    assert corpus_suttas(manifest) == {"mn10": (3, "a")}


def test_upsert_adds_updates_and_never_overwrites_a_deeper_card(tmp_path):
    db = Database(DatabaseSettings(url=f"sqlite:///{tmp_path / 'c.db'}"))
    Base.metadata.create_all(db.engine)
    with db.session_scope() as s:
        s.add(SuttaCard(uid="mn20", title="deep", card_text="deep text", card_level="v1"))
        s.add(SuttaCard(uid="mn10", title="old", card_text="old"))
    cards = build_v0_cards({"mn10": (1, "MN 10"), "mn20": (2, "MN 20"), "sn46.51": (3, "SN")}, {})
    with db.session_scope() as s:
        assert upsert_v0_cards(s, cards) == {"added": 1, "updated": 1, "kept_deeper": 1}
    with db.session_scope() as s:
        assert s.get(SuttaCard, "mn20").card_text == "deep text"
        assert s.get(SuttaCard, "mn10").title == "MN 10"
        assert len(s.scalars(select(SuttaCard)).all()) == 3
