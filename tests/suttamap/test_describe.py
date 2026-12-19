"""Sutta descriptions: batching, the checks, and the text that gets embedded."""

import hashlib
import json

import pytest
from pydantic import ValidationError

from evals.corpus import CorpusManifest, ManifestDoc
from suttamap.describe import (
    READ_WIDTH,
    Description,
    SuttaText,
    card_text_v1,
    check_descriptions,
    load_batch_texts,
    load_descriptions,
    missing_by_batch,
    plan_batches,
    render_readable,
    sutta_texts,
    write_batches,
)

TEXT = (
    "Mendicants, when your mind is scattered, give attention to the breath. "
    "Breathing in heavily, you know it. This is how restlessness is given up."
)


def make(uid="sn46.51", **over):
    fields = dict(
        uid=uid,
        model_version="test/describe_v1",
        gist="The Buddha teaches how to calm a scattered mind with the breath.",
        teaches=["uddhacca-kukkucca (restlessness and remorse)"],
        practice="Give attention to the breath when the mind is scattered.",
        audience="Monks",
        setting="At Savatthi, on the Buddha's own initiative",
        helps_with=["my mind keeps jumping around when I sit"],
        questions=["How do I settle a restless mind in meditation?"],
        cautions=None,
        quotes=["when your mind is scattered, give attention to the breath"],
    )
    fields.update(over)
    return Description(**fields)


def doc(document_id, uid, uuids):
    md5 = hashlib.md5(",".join(sorted(uuids)).encode()).hexdigest()
    return ManifestDoc(
        document_id=document_id,
        title=f"T {uid}",
        sutta_uid=uid,
        chunk_count=len(uuids),
        chunk_md5=md5,
    )


def manifest(*docs):
    return CorpusManifest(
        version="t",
        created_at="now",
        total_chunks=sum(d.chunk_count for d in docs),
        documents=list(docs),
    )


# --- the description model ---------------------------------------------------


def test_a_description_needs_its_fields():
    with pytest.raises(ValidationError):
        Description(uid="mn1", model_version="x", gist="Something long enough.")


def test_a_description_refuses_unknown_fields():
    with pytest.raises(ValidationError):
        make(summary="extra")


def test_quotes_must_be_long_enough_to_prove_anything():
    with pytest.raises(ValidationError):
        make(quotes=["the breath"])


def test_blank_list_items_are_refused():
    with pytest.raises(ValidationError):
        make(helps_with=["  "])


# --- reading the corpus ---------------------------------------------------------


def test_sutta_texts_joins_chunks_in_order_and_checks_the_manifest():
    m = manifest(doc(1, "mn1", ["a", "b"]), doc(2, "mn2", ["c"]))
    rows = [
        (1, "mn1", "a", "First part."),
        (1, "mn1", "b", "Second part."),
        (2, "mn2", "c", "Other."),
    ]
    texts, problems = sutta_texts(rows, m)
    assert problems == []
    assert texts["mn1"].text == "First part. Second part."
    assert texts["mn1"].words == 4
    assert texts["mn1"].title == "T mn1"


def test_sutta_texts_reports_a_corpus_that_drifted_from_the_manifest():
    m = manifest(doc(1, "mn1", ["a", "b"]), doc(2, "mn2", ["c"]))
    rows = [(1, "mn1", "a", "First part."), (1, "mn1", "x", "Changed.")]
    _, problems = sutta_texts(rows, m)
    assert any("mn1" in p for p in problems)
    assert any("mn2" in p for p in problems)


# --- batching -------------------------------------------------------------------


def st(uid, words, document_id=1):
    return SuttaText(uid=uid, document_id=document_id, title=uid, text="w " * words, words=words)


def test_batches_respect_the_word_budget_and_the_sutta_cap():
    texts = [st(f"s{i}", 10, i) for i in range(7)]
    batches = plan_batches(texts, word_budget=25, max_suttas=10)
    assert [len(b) for b in batches] == [2, 2, 2, 1]
    batches = plan_batches(texts, word_budget=1000, max_suttas=3)
    assert [len(b) for b in batches] == [3, 3, 1]


def test_a_sutta_longer_than_the_budget_gets_a_batch_to_itself():
    texts = [st("a", 10, 1), st("long", 500, 2), st("b", 10, 3)]
    batches = plan_batches(texts, word_budget=100, max_suttas=10)
    assert [[t.uid for t in b] for b in batches] == [["a"], ["long"], ["b"]]


def test_written_batches_round_trip(tmp_path):
    batches = plan_batches([st("a", 5, 1), st("b", 5, 2)], word_budget=6, max_suttas=10)
    write_batches(batches, tmp_path)
    texts, where = load_batch_texts(tmp_path)
    assert sorted(texts) == ["a", "b"]
    assert where == {"a": "001", "b": "002"}
    assert json.loads((tmp_path / "batch_001.json").read_text())["batch"] == "001"


def test_the_readable_copy_keeps_every_word_on_short_lines(tmp_path):
    # A file reader cuts long lines, so a sutta stored as one JSON line was read clipped.
    long_para = " ".join(f"word{i}" for i in range(3000))
    text = f"# Title\nShort opening line.\n{long_para}\nLast line."
    sutta = SuttaText(uid="mn10", document_id=1, title="Mindfulness", text=text, words=3004)
    write_batches([[sutta]], tmp_path)
    readable = (tmp_path / "batch_001.md").read_text()
    assert max(len(line) for line in readable.splitlines()) <= READ_WIDTH
    body = readable.split("=== mn10 · Mindfulness ===", 1)[1]
    assert body.split() == text.split()


def test_render_writes_readable_copies_for_batches_already_on_disk(tmp_path):
    batches = plan_batches([st("a", 5, 1), st("b", 5, 2)], word_budget=6, max_suttas=10)
    write_batches(batches, tmp_path)
    for md in tmp_path.glob("*.md"):
        md.unlink()
    assert render_readable(tmp_path) == 2
    assert sorted(p.name for p in tmp_path.glob("*.md")) == ["batch_001.md", "batch_002.md"]


# --- loading and checking descriptions ----------------------------------------


def test_load_descriptions_reports_malformed_lines(tmp_path):
    good = make().model_dump_json()
    (tmp_path / "batch_001.jsonl").write_text(
        good + "\n{not json}\n" + json.dumps({"uid": "mn1"}) + "\n"
    )
    descriptions, problems = load_descriptions(tmp_path)
    assert [d.uid for d in descriptions] == ["sn46.51"]
    assert len(problems) == 2
    assert all("batch_001.jsonl" in p for p in problems)


def test_a_clean_description_passes():
    assert check_descriptions([make()], {"sn46.51": TEXT}, eval_questions=[]) == []


def test_a_quote_that_is_not_in_the_text_fails():
    bad = make(quotes=["the mind is a radiant lotus of light"])
    problems = check_descriptions([bad], {"sn46.51": TEXT}, eval_questions=[])
    assert len(problems) == 1 and "sn46.51" in problems[0] and "quote" in problems[0]


def test_quotes_match_despite_case_spacing_and_curly_quotes():
    ok = make(quotes=["When your  mind is SCATTERED, give attention to the breath"])
    assert check_descriptions([ok], {"sn46.51": TEXT}, eval_questions=[]) == []


def test_unknown_and_duplicate_suttas_fail():
    problems = check_descriptions(
        [make(), make(), make(uid="zz9")], {"sn46.51": TEXT}, eval_questions=[]
    )
    assert any("twice" in p for p in problems)
    assert any("zz9" in p for p in problems)


def test_a_near_copy_of_an_eval_question_fails_without_printing_it():
    secret = "How do I settle a restless mind in meditation?!"
    problems = check_descriptions([make()], {"sn46.51": TEXT}, eval_questions=[secret])
    assert len(problems) == 1
    assert "eval question" in problems[0]
    assert "restless" not in problems[0]


def test_complete_mode_counts_missing_suttas():
    texts = {"sn46.51": TEXT, "mn1": "x", "mn2": "y"}
    problems = check_descriptions([make()], texts, eval_questions=[], require_complete=True)
    assert problems == ["2 suttas have no description yet"]


def test_missing_by_batch_lists_what_a_rerun_must_still_write():
    where = {"sn46.51": "001", "mn1": "001", "mn2": "002"}
    assert missing_by_batch(where, [make()]) == {"001": ["mn1"], "002": ["mn2"]}


# --- what gets embedded --------------------------------------------------------


def test_card_text_v1_puts_the_everyday_words_next_to_the_canonical_ones():
    text = card_text_v1("Food", "Āhārasutta", "On what feeds the hindrances.", make())
    assert text.startswith("Food / Āhārasutta")
    for part in (
        "On what feeds the hindrances.",
        "calm a scattered mind",
        "uddhacca-kukkucca",
        "my mind keeps jumping around",
        "How do I settle a restless mind",
    ):
        assert part in text
    assert "Monks" not in text  # who and where help reading, not finding


def test_card_text_v1_skips_a_missing_blurb():
    text = card_text_v1("Food", None, None, make())
    assert text.startswith("Food\n\n")


# --- loading into the table ----------------------------------------------------


def test_upsert_descriptions_builds_card_text_from_the_cards_and_updates_in_place(tmp_path):
    from config.settings import DatabaseSettings
    from db.database import Database
    from db.schema import Base, SuttaCard, SuttaDescription
    from suttamap.describe import upsert_descriptions
    from tests import sqlite_compat

    sqlite_compat.install()
    db = Database(DatabaseSettings(url=f"sqlite:///{tmp_path / 'd.db'}"))
    Base.metadata.create_all(db.engine)
    with db.session_scope() as s:
        s.add(
            SuttaCard(
                uid="sn46.51", card_text="x", title="Food", pali_title="Āhārasutta", blurb="B."
            )
        )
    with db.session_scope() as s:
        assert upsert_descriptions(s, [make()]) == {"added": 1, "updated": 0, "no_card": 0}
    with db.session_scope() as s:
        counts = upsert_descriptions(
            s, [make(gist="A new gist about the breath."), make(uid="zz1")]
        )
        assert counts == {"added": 0, "updated": 1, "no_card": 1}
    with db.session_scope() as s:
        row = s.get(SuttaDescription, "sn46.51")
        assert row.card_text.startswith("Food / Āhārasutta\n\nB.\n\nA new gist")
        assert row.fields["gist"] == "A new gist about the breath."
        assert row.model_version == "test/describe_v1" and row.reviewed is False


# --- safety: no crisis wording in the everyday fields --------------------------


@pytest.mark.parametrize(
    "phrase",
    [
        "I feel like I cannot go on",
        "my friend talks about not wanting to live",
        "I want to die",
        "thinking about suicide",
        "should I end my life",
        "I keep hurting myself",
    ],
)
def test_crisis_wording_in_helps_with_or_questions_fails(phrase):
    for field in ("helps_with", "questions"):
        problems = check_descriptions(
            [make(**{field: [phrase]})], {"sn46.51": TEXT}, eval_questions=[]
        )
        assert len(problems) == 1 and "crisis" in problems[0]


def test_a_factual_gist_about_a_suicide_is_allowed():
    told = make(
        gist="The monk Channa, gravely ill, takes his own life; the text records what was said."
    )
    assert check_descriptions([told], {"sn46.51": TEXT}, eval_questions=[]) == []


def test_ordinary_pain_wording_is_not_crisis_wording():
    ok = make(helps_with=["my back pain makes it hard to sit", "I can't go on retreat this year"])
    assert check_descriptions([ok], {"sn46.51": TEXT}, eval_questions=[]) == []
