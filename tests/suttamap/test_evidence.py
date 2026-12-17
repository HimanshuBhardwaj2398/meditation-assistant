from suttamap.curated import CuratedData, GuidanceEntry, Need, Source
from suttamap.evidence import (
    check_evidence,
    citation_to_uid,
    html_to_text,
    review_markdown,
    source_texts,
)

CANON = Source(
    id="canon",
    name="c",
    url="https://suttacentral.net",
    licence="CC0",
    side="map",
    storage="text_ok",
)
WHEEL = Source(
    id="wheel26",
    name="w",
    url="https://example.org/w26.html",
    licence="free",
    side="map",
    storage="refs_only",
)
NEED = Need(slug="restlessness", label="R", description="d")
WHEEL_TEXT = (
    "On restlessness the Buddha says, in SN 46:51, that calm of mind starves it. See also MN 20."
)


def data(*guidance):
    return CuratedData(sources=[CANON, WHEEL], needs=[NEED], guidance=list(guidance))


def g(uid, **evidence):
    source = "wheel26" if "cited_as" in evidence else "canon"
    return GuidanceEntry(
        need="restlessness", sutta_uid=uid, role="core", source_id=source, **evidence
    )


def test_citation_to_uid():
    assert citation_to_uid("SN 46:51") == "sn46.51"
    assert citation_to_uid("SN 46.51") == "sn46.51"
    assert citation_to_uid("MN 62") == "mn62"
    assert citation_to_uid("Ud 4.1") == "ud4.1"
    assert citation_to_uid("A.V.51") is None  # old PTS volume style: not read, so it fails loudly


def test_a_citation_found_in_the_source_passes():
    problems = check_evidence(
        data(g("sn46.51", cited_as="SN 46:51")), {"wheel26": WHEEL_TEXT}, lambda u: ""
    )
    assert problems == []


def test_a_citation_missing_from_the_source_fails():
    problems = check_evidence(
        data(g("an5.51", cited_as="AN 5:51")), {"wheel26": WHEEL_TEXT}, lambda u: ""
    )
    assert any("not found in the text of 'wheel26'" in p for p in problems)


def test_mn_2_does_not_match_mn_20():
    problems = check_evidence(
        data(g("mn2", cited_as="MN 2")), {"wheel26": WHEEL_TEXT}, lambda u: ""
    )
    assert any("not found" in p for p in problems)


def test_a_citation_naming_another_sutta_fails():
    problems = check_evidence(
        data(g("an9.3", cited_as="SN 46:51")), {"wheel26": WHEEL_TEXT}, lambda u: ""
    )
    assert any("names 'sn46.51'" in p for p in problems)


def test_a_renumbered_citation_passes_with_a_quote_from_the_mapped_sutta():
    # Older editions number some suttas differently from SuttaCentral: a teacher's
    # "SN 46:51" can be our sn46.52. The quote proves which sutta is meant.
    entry = g("sn46.52", cited_as="SN 46:51")
    entry.quote = "calm of mind starves it"
    texts = {"sn46.52": "Here calm of mind starves it, the Buddha said."}
    assert check_evidence(data(entry), {"wheel26": WHEEL_TEXT}, texts.get) == []


def test_a_renumbered_citation_still_needs_the_quote_to_be_in_that_sutta():
    entry = g("sn46.52", cited_as="SN 46:51")
    entry.quote = "calm of mind starves it"
    problems = check_evidence(data(entry), {"wheel26": WHEEL_TEXT}, {"sn46.52": "other"}.get)
    assert any("quote not found in sn46.52" in p for p in problems)


def test_a_quote_must_be_in_the_suttas_own_text():
    texts = {"sn46.51": "And what starves restlessness?  There is the  settling of the mind."}
    ok = check_evidence(
        data(g("sn46.51", quote="there is the settling of the mind")), {}, texts.get
    )
    bad = check_evidence(data(g("sn46.51", quote="calm abiding is the cure")), {}, texts.get)
    assert ok == [] and any("quote not found in sn46.51" in p for p in bad)


def test_html_to_text_drops_tags_and_scripts():
    assert html_to_text("<p>SN&nbsp;46:51</p><script>x()</script><b>calm</b>") == "SN 46:51 calm"


def test_source_texts_fetch_once_then_use_the_cache(tmp_path):
    calls = []

    def fetch(url):
        calls.append(url)
        return "<p>SN 46:51</p>"

    for _ in range(2):
        assert source_texts([WHEEL], tmp_path, fetch=fetch) == {"wheel26": "SN 46:51"}
    assert calls == ["https://example.org/w26.html"]


def test_the_review_copy_shows_the_sources_words_around_each_citation():
    review = review_markdown(data(g("sn46.51", cited_as="SN 46:51")), {"wheel26": WHEEL_TEXT})
    assert "restlessness -> sn46.51" in review and "calm of mind starves it" in review
