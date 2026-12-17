"""Each rule has a failing example and a passing one."""

import pytest
import yaml

from core.exceptions import SuttaMapCheckError
from evals.dataset import Dimensions, EvalRow, save_dataset
from suttamap.checks import (
    assert_clean,
    check_corpus_uids,
    check_curated,
    check_eval_rows,
    main,
)
from suttamap.curated import CuratedData, GuidanceEntry, Need, SequenceDef, Source

CANON = Source(
    id="canon",
    name="Canon",
    url="https://suttacentral.net",
    licence="CC0",
    side="map",
    storage="text_ok",
)
WHEEL = Source(
    id="wheel26",
    name="Wheel 26",
    url="https://accesstoinsight.org/w26.html",
    licence="free distribution",
    author="Nyanaponika Thera",
    side="map",
    storage="refs_only",
)
DT = Source(
    id="dhammatalks",
    name="dhammatalks",
    url="https://www.dhammatalks.org",
    licence="CC BY-NC",
    author="Thanissaro Bhikkhu",
    side="eval",
    storage="refs_only",
)
RESTLESS = Need(
    slug="restlessness",
    label="Restlessness",
    description="Can't settle",
    example_phrasings=["I keep fidgeting and can't sit still"],
    canonical_terms=["uddhacca"],
)


def data(**overrides) -> CuratedData:
    base = {
        "sources": [CANON, WHEEL, DT],
        "needs": [RESTLESS],
        "guidance": [
            GuidanceEntry(
                need="restlessness",
                sutta_uid="sn46.51",
                role="core",
                source_id="canon",
                note="what feeds and starves it",
                quote="the settling of the mind",
            )
        ],
        "sequences": [],
    }
    return CuratedData(**{**base, **overrides})


def row(question, label_source=None, rid="r1") -> EvalRow:
    return EvalRow(
        id=rid,
        question=question,
        sutta_uids=["sn46.51"],
        dimensions=Dimensions(
            question_type="practical", persona="new_meditator", register="colloquial"
        ),
        origin="manual",
        label_source=label_source,
    )


def test_clean_data_has_no_problems():
    assert check_curated(data()) == []


def test_excluded_sources_are_refused():
    banned = Source(
        id="cips",
        name="Index",
        url="https://index.readingfaithfully.org",
        licence="all rights reserved",
        side="map",
        storage="refs_only",
    )
    problems = check_curated(data(sources=[CANON, DT, banned]))
    assert any("excluded" in p and "cips" in p for p in problems)


def test_a_host_on_both_sides_is_refused():
    leak = Source(
        id="dt_map",
        name="dhammatalks again",
        url="https://dhammatalks.org/x",
        licence="CC BY-NC",
        side="map",
        storage="refs_only",
    )
    problems = check_curated(data(sources=[CANON, WHEEL, DT, leak]))
    assert any("dhammatalks.org" in p and "both" in p for p in problems)


def test_an_author_on_both_sides_is_refused():
    leak = Source(
        id="than_ati",
        name="Thanissaro on ATI",
        url="https://accesstoinsight.org/t",
        licence="CC BY",
        author="Thanissaro Bhikkhu",
        side="map",
        storage="text_ok",
    )
    problems = check_curated(data(sources=[CANON, WHEEL, DT, leak]))
    assert any("thanissaro bhikkhu" in p and "both" in p for p in problems)


def test_guidance_citing_an_eval_source_is_refused():
    g = GuidanceEntry(
        need="restlessness",
        sutta_uid="an9.3",
        role="core",
        source_id="dhammatalks",
        cited_as="AN 9:3",
    )
    problems = check_curated(data(guidance=[g]))
    assert any("eval-side" in p for p in problems)


def test_unknown_need_and_unknown_source_are_refused():
    g = GuidanceEntry(
        need="boredom", sutta_uid="an9.3", role="core", source_id="nowhere", quote="x"
    )
    problems = check_curated(data(guidance=[g]))
    assert any("unknown need 'boredom'" in p for p in problems)
    assert any("unknown source 'nowhere'" in p for p in problems)


def test_refs_only_notes_stay_short():
    g = GuidanceEntry(
        need="restlessness",
        sutta_uid="an9.3",
        role="core",
        source_id="wheel26",
        note="x" * 201,
        cited_as="AN 9:3",
    )
    problems = check_curated(data(guidance=[g]))
    assert any("refs_only" in p for p in problems)


def test_duplicate_guidance_is_refused():
    g = GuidanceEntry(
        need="restlessness",
        sutta_uid="sn46.51",
        role="core",
        source_id="canon",
        quote="the settling of the mind",
    )
    problems = check_curated(data(guidance=[g, g]))
    assert any("twice" in p for p in problems)


def test_guidance_needs_evidence():
    g = GuidanceEntry(need="restlessness", sutta_uid="an9.3", role="core", source_id="canon")
    problems = check_curated(data(guidance=[g]))
    assert any("needs evidence" in p for p in problems)


def test_quotes_stay_short():
    g = GuidanceEntry(
        need="restlessness", sutta_uid="an9.3", role="core", source_id="canon", quote="x" * 301
    )
    assert any("quote is 301 characters" in p for p in check_curated(data(guidance=[g])))


def test_sequences_must_cite_map_sources():
    seq = SequenceDef(id="gradual", source_id="dhammatalks", steps=["mn27", "mn107"])
    problems = check_curated(data(sequences=[seq]))
    assert any("sequence 'gradual'" in p and "eval-side" in p for p in problems)


def test_eval_rows_labelled_from_the_map_side_are_refused():
    problems = check_eval_rows([row("why can't I calm down when I sit", "canon")], data())
    assert any("map-side" in p for p in problems)


def test_eval_rows_that_copy_an_example_phrasing_are_refused():
    problems = check_eval_rows([row("I keep fidgeting and cannot sit still")], data())
    assert any("near-copy" in p for p in problems)


def test_a_differently_worded_question_passes():
    assert (
        check_eval_rows([row("what does the Buddha say about worry", "dhammatalks")], data()) == []
    )


def test_corpus_uids_catch_typos():
    seq = SequenceDef(id="gradual", source_id="canon", steps=["mn27", "mn107"])
    problems = check_corpus_uids(data(sequences=[seq]), corpus_uids={"sn46.51", "mn27"})
    assert problems == ["sequence 'gradual': sutta 'mn107' is not in the corpus"]


def test_assert_clean_raises_with_every_problem():
    with pytest.raises(SuttaMapCheckError) as info:
        assert_clean(["one", "two"])
    assert info.value.problems == ["one", "two"]
    assert_clean([])  # no problems, no error


def test_cli_fails_on_a_planted_both_sides_source(tmp_path, capsys):
    leak = {
        "id": "dt_map",
        "name": "x",
        "url": "https://dhammatalks.org/y",
        "licence": "x",
        "side": "map",
        "storage": "refs_only",
    }
    sources = [s.model_dump(exclude_none=True) for s in (CANON, DT)] + [leak]
    (tmp_path / "sources.yaml").write_text(yaml.safe_dump({"sources": sources}))
    assert main(["--data-dir", str(tmp_path)]) == 1
    assert "FAIL" in capsys.readouterr().out


def test_cli_passes_clean_data_and_eval_rows(tmp_path, capsys):
    sources = [s.model_dump(exclude_none=True) for s in (CANON, DT)]
    (tmp_path / "sources.yaml").write_text(yaml.safe_dump({"sources": sources}))
    rows = tmp_path / "rows.jsonl"
    save_dataset([row("what does the Buddha say about worry", "dhammatalks")], rows)
    assert main(["--data-dir", str(tmp_path), "--eval", str(rows)]) == 0
    assert "OK" in capsys.readouterr().out
