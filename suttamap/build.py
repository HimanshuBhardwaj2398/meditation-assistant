"""Build the sutta map: curated YAML -> tables, v0 cards, links, card vectors.

    poetry run python -m suttamap.build check [--eval data/evals/suttamap_slice_v1.jsonl]
    poetry run python -m suttamap.build evidence      # verify guidance against its documents
    poetry run python -m suttamap.build load  [--dry-run]
    poetry run python -m suttamap.build cards [--dry-run] [--refetch]
    poetry run python -m suttamap.build links [--dry-run]
    poetry run python -m suttamap.build embed [--dry-run]
    poetry run python -m suttamap.build all   [--dry-run]
    poetry run python -m suttamap.build descriptions [--dry-run]       # round 2, not in all
    poetry run python -m suttamap.build embed-descriptions [--dry-run]

Every step runs the checks first and stops on any problem. Writes go to the
database in DB_URL, which must be at the Alembic head. Each step commits on its
own; embed commits per batch, so a stopped run resumes where it left off.
"""

from __future__ import annotations

import argparse
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any, Optional

from evals.corpus import CorpusManifest
from evals.dataset import load_dataset
from suttamap.cards import corpus_suttas
from suttamap.checks import check_corpus_uids, check_curated, check_eval_rows
from suttamap.curated import CuratedData, load_curated

logger = logging.getLogger(__name__)

STEPS = ("evidence", "load", "cards", "links", "embed")
# Round 2 steps, run by name only: they need the descriptions written first.
DESCRIPTION_STEPS = ("descriptions", "embed-descriptions")
BUILD_DIR = Path("data/suttamap/build")

Corpus = dict[str, tuple[int, str]]


def _evidence(args: argparse.Namespace, data: CuratedData, corpus: Corpus) -> None:
    from suttamap.evidence import check_evidence, corpus_sutta_text, review_markdown, source_texts

    cited = {g.source_id for g in data.guidance if g.cited_as}
    texts = source_texts([s for s in data.sources if s.id in cited], BUILD_DIR / "sources")
    review = BUILD_DIR / "review.md"
    review.parent.mkdir(parents=True, exist_ok=True)
    review.write_text(review_markdown(data, texts))
    problems = check_evidence(data, texts, corpus_sutta_text)
    for problem in problems:
        print(f"FAIL {problem}")
    if problems:
        raise SystemExit(1)
    print(f"evidence: all {len(data.guidance)} guidance entries verified; review copy: {review}")


def _load(args: argparse.Namespace, data: CuratedData, corpus: Corpus) -> None:
    if args.dry_run:
        print(
            f"load: would load {len(data.sources)} sources, {len(data.needs)} needs, "
            f"{len(data.guidance)} guidance entries"
        )
        return
    from db.database import session_scope
    from suttamap.tables import load_curated_tables

    with session_scope() as session:
        print(f"load: {load_curated_tables(session, data)}")


def _cards(args: argparse.Namespace, data: CuratedData, corpus: Corpus) -> None:
    from suttamap.cards import build_v0_cards, fetch_blurbs, load_blurbs, save_blurbs

    snapshot = BUILD_DIR / "blurbs.json"
    if snapshot.exists() and not args.refetch:
        blurbs = load_blurbs(snapshot)
    else:
        blurbs = fetch_blurbs(corpus)
        save_blurbs(blurbs, snapshot)
    cards = build_v0_cards(corpus, blurbs)
    with_blurb = sum(1 for c in cards if c.blurb)
    with_level = sum(1 for c in cards if c.level)
    print(f"cards: {len(cards)} cards, {with_blurb} with a blurb, {with_level} with a level")
    if args.dry_run:
        return
    from db.database import session_scope
    from suttamap.cards import upsert_v0_cards

    with session_scope() as session:
        print(f"cards: {upsert_v0_cards(session, cards)}")


def _links(args: argparse.Namespace, data: CuratedData, corpus: Corpus) -> None:
    from atlas.explore import FAMILY_THRESHOLD
    from atlas.loader import load as load_atlas
    from atlas.pericopes import families
    from ingestion.suttacentral import _default_fetch_json
    from suttamap.links import (
        PARALLELS_URL,
        formula_pairs,
        parallel_pairs,
        sequence_links,
    )

    uids = set(corpus)
    parallels = parallel_pairs(_default_fetch_json(PARALLELS_URL), uids)  # type: ignore[arg-type]
    vectors, frame = load_atlas()
    labels, _ = families(vectors, frame, FAMILY_THRESHOLD)
    formulas = formula_pairs(labels.tolist(), list(frame["sutta_uid"]), uids)
    sequences = sequence_links(data.sequences)
    print(
        f"links: {len(parallels)} parallel, {len(formulas)} same_formula, "
        f"{len(sequences)} next_step"
    )
    if args.dry_run:
        return
    from db.database import session_scope
    from suttamap.links import write_links

    with session_scope() as session:
        write_links(session, "parallel", ((a, b, "suttacentral") for a, b in parallels))
        write_links(session, "same_formula", ((a, b, None) for a, b in formulas))
        write_links(session, "next_step", sequences)


def _embed(args: argparse.Namespace, data: CuratedData, corpus: Corpus) -> None:
    from config.settings import SuttaMapSettings
    from db.schema import SuttaCard

    _embed_texts(args, SuttaCard, SuttaMapSettings().card_collection, "cards")


def _descriptions(args: argparse.Namespace, data: CuratedData, corpus: Corpus) -> None:
    from suttamap.describe import (
        check_descriptions,
        eval_questions,
        load_batch_texts,
        load_descriptions,
    )

    texts, _ = load_batch_texts()
    descriptions, problems = load_descriptions()
    problems += check_descriptions(descriptions, texts, eval_questions())
    if problems:
        for problem in problems:
            print(f"FAIL {problem}")
        raise SystemExit(1)
    print(
        f"descriptions: {len(descriptions)} checked clean, {len(texts) - len(descriptions)} missing"
    )
    if args.dry_run:
        return
    from db.database import session_scope
    from suttamap.describe import upsert_descriptions

    with session_scope() as session:
        print(f"descriptions: {upsert_descriptions(session, descriptions)}")


def _embed_descriptions(args: argparse.Namespace, data: CuratedData, corpus: Corpus) -> None:
    from config.settings import SuttaMapSettings
    from db.schema import SuttaDescription

    _embed_texts(args, SuttaDescription, SuttaMapSettings().description_collection, "descriptions")


def _embed_texts(args: argparse.Namespace, model: Any, collection: str, label: str) -> None:
    """One vector per row of model (uid, card_text), resumable by text hash."""
    from sqlalchemy import select

    from db.database import session_scope
    from ingestion.embed import VectorStoreConfig, VectorStoreManager
    from suttamap.embed import CardText, embed_batch, existing_hashes, stale_cards

    manager = VectorStoreManager(VectorStoreConfig(collection_name=collection))
    if not args.dry_run:
        manager.vector_store  # creates the collection if it is new; a dry run must not
    with session_scope() as session:
        cards = [
            CardText(uid, card_text)
            for uid, card_text in session.execute(
                select(model.uid, model.card_text).order_by(model.uid)
            )
        ]
        # A collection that does not exist yet simply has no rows to report.
        stale = stale_cards(cards, existing_hashes(session, collection))
    tokens = sum(len(c.text) for c in stale) // 4
    print(f"embed: {len(stale)} of {len(cards)} {label} need vectors (~{tokens:,} tokens)")
    if args.dry_run:
        return
    size = manager.config.batch_size
    for start in range(0, len(stale), size):
        with session_scope() as session:
            embed_batch(session, manager, stale[start : start + size], collection)
        print(f"embed: {min(start + size, len(stale))}/{len(stale)}")


HANDLERS: dict[str, Callable[[argparse.Namespace, CuratedData, Corpus], None]] = {
    "evidence": _evidence,
    "load": _load,
    "cards": _cards,
    "links": _links,
    "embed": _embed,
    "descriptions": _descriptions,
    "embed-descriptions": _embed_descriptions,
}


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Build the sutta map")
    parser.add_argument("step", choices=["check", *STEPS, *DESCRIPTION_STEPS, "all"])
    parser.add_argument("--data-dir", default="data/suttamap")
    parser.add_argument("--manifest", default="data/evals/corpus_manifest_v2.json")
    parser.add_argument("--eval", nargs="*", default=[], help="eval JSONL files to check too")
    parser.add_argument("--dry-run", action="store_true", help="report what would change")
    parser.add_argument("--refetch", action="store_true", help="refetch SuttaCentral blurbs")
    args = parser.parse_args(argv)

    data = load_curated(args.data_dir)
    corpus = corpus_suttas(CorpusManifest.load(args.manifest))
    problems = check_curated(data) + check_corpus_uids(data, set(corpus))
    for path in args.eval:
        problems += check_eval_rows(load_dataset(path), data)
    if problems:
        for problem in problems:
            print(f"FAIL {problem}")
        return 1
    print(
        f"checks: OK ({len(data.needs)} needs, {len(data.guidance)} guidance, {len(corpus)} suttas)"
    )
    if args.step == "check":
        return 0

    steps = STEPS if args.step == "all" else (args.step,)
    writing = [s for s in steps if s != "evidence"]
    if writing and not args.dry_run:
        from db.database import get_database

        get_database().require_current_schema()
    for step in steps:
        HANDLERS[step](args, data, corpus)
    return 0


if __name__ == "__main__":  # pragma: no cover
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    raise SystemExit(main())
