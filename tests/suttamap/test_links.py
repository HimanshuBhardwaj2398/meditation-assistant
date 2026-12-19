from sqlalchemy import select

from config.settings import DatabaseSettings
from db.database import Database
from db.schema import Base, SuttaLink
from suttamap.curated import SequenceDef
from suttamap.links import formula_pairs, parallel_pairs, ref_uid, sequence_links, write_links
from tests import sqlite_compat

sqlite_compat.install()


def test_ref_uid_strips_marks_and_segments():
    assert ref_uid("~sn1.20#28.1") == "sn1.20"
    assert ref_uid("mn10") == "mn10"


def test_parallel_pairs_keep_corpus_suttas_only():
    entries = [
        {"parallels": ["mn10#1.1", "~dn22", "ma98", "mn10#2.3"]},
        {"mentions": ["mn1", "mn2"]},
    ]
    assert parallel_pairs(entries, {"mn10", "dn22", "mn1", "mn2"}) == {("dn22", "mn10")}


def test_formula_pairs_skip_singletons_and_huge_families():
    labels = [0, 0, 1, 1, 2] + [3] * 13
    uids = ["mn10", "dn22", "mn1", "mn1", "sn1.1"] + [f"an4.{i}" for i in range(13)]
    corpus = set(uids)
    assert formula_pairs(labels, uids, corpus, max_family_suttas=12) == {("dn22", "mn10")}


def test_sequence_links_follow_the_steps_in_order():
    seq = SequenceDef(id="g", source_id="canon", steps=["mn27", "mn107", "mn39"])
    assert sequence_links([seq]) == {("mn27", "mn107", "canon"), ("mn107", "mn39", "canon")}


def test_write_links_replaces_one_kind_only(tmp_path):
    db = Database(DatabaseSettings(url=f"sqlite:///{tmp_path / 'l.db'}"))
    Base.metadata.create_all(db.engine)
    with db.session_scope() as s:
        write_links(s, "parallel", {("dn22", "mn10", None)})
        write_links(s, "same_formula", {("mn1", "mn2", None)})
    with db.session_scope() as s:
        assert write_links(s, "parallel", {("an1.1", "sn1.1", None)}) == 1
    with db.session_scope() as s:
        rows = {(r.kind, r.src_uid) for r in s.scalars(select(SuttaLink))}
        assert rows == {("parallel", "an1.1"), ("same_formula", "mn1")}
