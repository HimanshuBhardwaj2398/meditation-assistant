"""Leakage and licence checks. The build refuses curated data that breaks them.

1. A source sits on exactly one side: no host and no named author appears on both.
2. Guidance and sequences cite only known, map-side sources.
3. An eval question is never a near-copy of a need's example phrasing, so the
   classifier cannot win by having memorised the test.
4. A refs_only source keeps only short notes of our own.
And sources whose terms rule them out never appear at all (research doc section 4).

    poetry run python -m suttamap.checks --eval data/evals/suttamap_slice_v1.jsonl
"""

from __future__ import annotations

import argparse
import difflib
import re
from collections.abc import Callable, Iterable
from typing import Optional
from urllib.parse import urlparse

from core.exceptions import SuttaMapCheckError
from evals.dataset import EvalRow, load_dataset
from suttamap.curated import CuratedData, Source, load_curated

NEAR_COPY_RATIO = 0.8
REFS_ONLY_NOTE_LIMIT = 200
QUOTE_LIMIT = 300

EXCLUDED = {
    "readingfaithfully.org": "the Comprehensive Index of Pali Suttas forbids any AI use",
    "abhayagiri.org/questions": "the Ajahn Pasanno archive needs written permission first",
}


def _host(url: str) -> str:
    netloc = urlparse(url if "://" in url else f"https://{url}").netloc.lower()
    return netloc.removeprefix("www.")


def _author(source: Source) -> str:
    return (source.author or "").strip().lower()


def _normal(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


def _both_sides(sources: list[Source], key: Callable[[Source], str], label: str) -> list[str]:
    sides: dict[str, set[str]] = {}
    for source in sources:
        value = key(source)
        if value:
            sides.setdefault(value, set()).add(source.side)
    return [
        f"{label} {value!r} appears on both the map and the eval side"
        for value, seen in sorted(sides.items())
        if seen == {"map", "eval"}
    ]


def _cites(where: str, source_id: str, sources: dict[str, Source]) -> list[str]:
    source = sources.get(source_id)
    if source is None:
        return [f"{where}: unknown source {source_id!r}"]
    if source.side != "map":
        return [f"{where}: cites eval-side source {source_id!r}; eval sources never feed the map"]
    return []


def check_curated(data: CuratedData) -> list[str]:
    """Every rule that can be checked from the curated files alone."""
    problems: list[str] = []
    sources: dict[str, Source] = {}
    for source in data.sources:
        if source.id in sources:
            problems.append(f"source {source.id!r} is listed twice")
        sources[source.id] = source
        for fragment, why in EXCLUDED.items():
            if fragment in source.url.lower():
                problems.append(f"source {source.id!r} is excluded: {why}")
    problems += _both_sides(data.sources, lambda s: _host(s.url), "host")
    problems += _both_sides(data.sources, _author, "author")

    slugs = [n.slug for n in data.needs]
    problems += [
        f"need {s!r} is defined twice" for s in sorted({s for s in slugs if slugs.count(s) > 1})
    ]

    seen: set[tuple[str, str, str]] = set()
    for i, entry in enumerate(data.guidance, start=1):
        where = f"guidance #{i} ({entry.need} -> {entry.sutta_uid})"
        key = (entry.need, entry.sutta_uid, entry.source_id)
        if key in seen:
            problems.append(f"{where}: listed twice for the same source")
        seen.add(key)
        if entry.need not in slugs:
            problems.append(f"{where}: unknown need {entry.need!r}")
        problems += _cites(where, entry.source_id, sources)
        if not (entry.cited_as or entry.quote):
            problems.append(
                f"{where}: needs evidence, either cited_as (teacher sources) or quote (canon)"
            )
        if entry.quote and len(entry.quote) > QUOTE_LIMIT:
            problems.append(
                f"{where}: quote is {len(entry.quote)} characters (limit {QUOTE_LIMIT})"
            )
        cited = sources.get(entry.source_id)
        if cited and cited.storage == "refs_only" and len(entry.note) > REFS_ONLY_NOTE_LIMIT:
            problems.append(
                f"{where}: note is {len(entry.note)} characters but {entry.source_id!r} is "
                f"refs_only (limit {REFS_ONLY_NOTE_LIMIT}); keep it to your own short words"
            )
    for sequence in data.sequences:
        problems += _cites(f"sequence {sequence.id!r}", sequence.source_id, sources)
    return problems


def check_corpus_uids(data: CuratedData, corpus_uids: set[str]) -> list[str]:
    """Every sutta the curated files name must be in the corpus, or it silently finds nothing."""
    problems = [
        f"guidance #{i} ({g.need}): sutta {g.sutta_uid!r} is not in the corpus"
        for i, g in enumerate(data.guidance, start=1)
        if g.sutta_uid not in corpus_uids
    ]
    for sequence in data.sequences:
        problems += [
            f"sequence {sequence.id!r}: sutta {uid!r} is not in the corpus"
            for uid in sequence.steps
            if uid not in corpus_uids
        ]
    return problems


def check_eval_rows(rows: Iterable[EvalRow], data: CuratedData) -> list[str]:
    """Rules that tie an eval set to the map: held-out labels, no copied phrasings."""
    sources = {s.id: s for s in data.sources}
    phrasings = [(n.slug, _normal(p)) for n in data.needs for p in n.example_phrasings]
    problems: list[str] = []
    for row in rows:
        if row.label_source is not None:
            source = sources.get(row.label_source)
            if source is None:
                problems.append(f"eval row {row.id}: unknown label_source {row.label_source!r}")
            elif source.side != "eval":
                problems.append(
                    f"eval row {row.id}: labelled from map-side source {row.label_source!r}"
                )
        question = _normal(row.question)
        for slug, phrasing in phrasings:
            ratio = difflib.SequenceMatcher(None, question, phrasing).ratio()
            if ratio >= NEAR_COPY_RATIO:
                problems.append(
                    f"eval row {row.id} is a near-copy ({ratio:.2f}) of an example "
                    f"phrasing of need {slug!r}"
                )
    return problems


def assert_clean(problems: list[str]) -> None:
    if problems:
        raise SuttaMapCheckError(problems)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check the sutta map's curated data")
    parser.add_argument("--data-dir", default="data/suttamap")
    parser.add_argument("--eval", nargs="*", default=[], help="eval JSONL files to check too")
    args = parser.parse_args(argv)

    data = load_curated(args.data_dir)
    problems = check_curated(data)
    for path in args.eval:
        problems += check_eval_rows(load_dataset(path), data)
    if problems:
        for problem in problems:
            print(f"FAIL {problem}")
        return 1
    print(
        f"OK: {len(data.sources)} sources, {len(data.needs)} needs, "
        f"{len(data.guidance)} guidance entries, {len(args.eval)} eval file(s)"
    )
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
