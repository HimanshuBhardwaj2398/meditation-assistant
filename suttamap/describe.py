"""Sutta descriptions: one card per sutta that says what it holds and what it is for.

The descriptions run the map the other way round from guidance. Guidance starts
from a fixed list of needs and points at suttas. A description starts from the
sutta's own text: what it teaches, what it asks the listener to do, who it is
for, the problems it speaks to and the questions it answers, in everyday
words. Every sutta gets one, so the map's coverage holds by construction.

    poetry run python -m suttamap.describe prepare          # corpus -> batch files to describe
    poetry run python -m suttamap.describe render           # readable copies of the batch files
    poetry run python -m suttamap.describe todo             # batches that still miss descriptions
    poetry run python -m suttamap.describe check [--batch 007] [--complete]
    poetry run python -m suttamap.describe review [--batch 007] [--n 20]

The text to describe comes from the database in DB_URL, checked chunk by chunk
against the frozen corpus manifest. Batch files land in
data/suttamap/build/describe_in/ (gitignored). The descriptions are written
from those files alone, by the prompt in suttamap/prompts/, into
data/suttamap/descriptions/ (in git, the source of truth). A description that
fails the checks is rewritten, never patched by hand.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import random
import re
import textwrap
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any, NamedTuple, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from evals.corpus import CorpusManifest
from suttamap.checks import NEAR_COPY_RATIO
from suttamap.evidence import _normal

WORD_BUDGET = 25_000
MAX_SUTTAS = 60
MIN_QUOTE_WORDS = 4
# A file reader cuts lines past about 2,000 characters, and the JSON keeps each sutta on
# one line, so a writer reading the JSON saw long suttas clipped. Writers read the
# batch_NNN.md copy instead, wrapped well under that limit; the check still reads the JSON.
READ_WIDTH = 500
# Crisis wording must never sit in the everyday fields (helps_with, questions): they are
# what an everyday question matches, and some suttas tell of monks who took their own
# lives (MN 144, SN 22.87, SN 54.9). Someone at risk must not be matched to those. A
# factual gist may still say what happened. Prompt rule 7 (describe_v3).
CRISIS = re.compile(
    r"\b(?:suicid\w*|kill(?:ing)? myself|(?:end|take|ending|taking) (?:my|one'?s) (?:own )?life"
    r"|want(?:s|ing)? to die|wish(?:ing)? (?:i|I) (?:was|were) dead|no reason to live"
    r"|(?:not|don'?t|doesn'?t) want(?:ing)? to (?:live|be alive|go on)|not wanting to (?:live|go on)"
    r"|self[- ]harm\w*|(?:hurt|harm)(?:ing)? myself)\b"
    r"|\bcan(?:no|')?t go on(?: anymore| living| like this)?\s*[.!?]*$",
    re.IGNORECASE,
)
MANIFEST = Path("data/evals/corpus_manifest_v2.json")
IN_DIR = Path("data/suttamap/build/describe_in")
OUT_DIR = Path("data/suttamap/descriptions")
REVIEW_PATH = Path("data/suttamap/build/describe_review.md")
EVAL_DIR = Path("data/evals")

CHUNKS_SQL = """
    SELECT d.id, d.doc_metadata->>'uid', c.uuid, c.chunk_text
      FROM documents d JOIN chunks c ON c.document_id = d.id
     WHERE d.status = 'completed'
     ORDER BY d.id, c.chunk_index
"""

Row = tuple[int, Optional[str], str, str]


class SuttaText(NamedTuple):
    uid: str
    document_id: int
    title: str
    text: str
    words: int


class Description(BaseModel):
    """What one sutta holds and what it is for, written from its own text."""

    model_config = ConfigDict(extra="forbid")

    uid: str
    model_version: str
    gist: str = Field(min_length=10)
    teaches: list[str] = Field(min_length=1, max_length=8)
    practice: Optional[str] = None
    audience: str
    setting: str
    helps_with: list[str] = Field(min_length=1, max_length=6)
    questions: list[str] = Field(min_length=1, max_length=5)
    cautions: Optional[str] = None
    quotes: list[str] = Field(min_length=1, max_length=6)

    @field_validator("teaches", "helps_with", "questions", "quotes")
    @classmethod
    def _no_blank_items(cls, values: list[str]) -> list[str]:
        cleaned = [v.strip() for v in values]
        if any(not v for v in cleaned):
            raise ValueError("list items must not be blank")
        return cleaned

    @field_validator("quotes")
    @classmethod
    def _quotes_long_enough(cls, values: list[str]) -> list[str]:
        short = [v for v in values if len(v.split()) < MIN_QUOTE_WORDS]
        if short:
            raise ValueError(f"each quote needs at least {MIN_QUOTE_WORDS} words")
        return values

    @field_validator("practice", "cautions")
    @classmethod
    def _blank_is_none(cls, value: Optional[str]) -> Optional[str]:
        return value.strip() or None if value is not None else None


# --- reading the corpus ---------------------------------------------------------


def _uuid_md5(uuids: Iterable[str]) -> str:
    """The manifest's fingerprint: md5 of the sorted chunk uuids, comma-joined."""
    return hashlib.md5(",".join(sorted(uuids)).encode()).hexdigest()


def sutta_texts(
    rows: Iterable[Row], manifest: CorpusManifest
) -> tuple[dict[str, SuttaText], list[str]]:
    """Join each manifest document's chunks into one text; report any drift from the manifest.

    rows are (document id, uid, chunk uuid, chunk text), ordered by document and chunk index.
    """
    parts: dict[int, list[str]] = defaultdict(list)
    uuids: dict[int, list[str]] = defaultdict(list)
    for document_id, _uid, uuid, chunk_text in rows:
        parts[document_id].append(chunk_text)
        uuids[document_id].append(str(uuid))

    texts: dict[str, SuttaText] = {}
    problems: list[str] = []
    for doc in manifest.documents:
        if not doc.sutta_uid:
            continue
        if doc.document_id not in parts:
            problems.append(
                f"{doc.sutta_uid}: document {doc.document_id} is missing from the corpus"
            )
            continue
        if _uuid_md5(uuids[doc.document_id]) != doc.chunk_md5:
            problems.append(
                f"{doc.sutta_uid}: document {doc.document_id} no longer matches the manifest"
            )
            continue
        text = " ".join(parts[doc.document_id])
        texts[doc.sutta_uid] = SuttaText(
            doc.sutta_uid, doc.document_id, doc.title, text, len(text.split())
        )
    return texts, problems


def read_corpus(
    manifest: CorpusManifest,
) -> tuple[dict[str, SuttaText], list[str]]:  # pragma: no cover
    from sqlalchemy import text

    from db.database import session_scope

    with session_scope() as session:
        rows = [tuple(r) for r in session.execute(text(CHUNKS_SQL))]
    return sutta_texts(rows, manifest)  # type: ignore[arg-type]


# --- batching -------------------------------------------------------------------


def plan_batches(
    texts: list[SuttaText], word_budget: int = WORD_BUDGET, max_suttas: int = MAX_SUTTAS
) -> list[list[SuttaText]]:
    """Consecutive suttas, up to a word budget and a sutta cap. A long sutta goes alone."""
    batches: list[list[SuttaText]] = []
    current: list[SuttaText] = []
    words = 0
    for item in texts:
        if item.words > word_budget:
            if current:
                batches.append(current)
            batches.append([item])
            current, words = [], 0
            continue
        if current and (words + item.words > word_budget or len(current) >= max_suttas):
            batches.append(current)
            current, words = [], 0
        current.append(item)
        words += item.words
    if current:
        batches.append(current)
    return batches


def write_batches(batches: list[list[SuttaText]], in_dir: Path = IN_DIR) -> None:
    in_dir.mkdir(parents=True, exist_ok=True)
    for old in [*in_dir.glob("batch_*.json"), *in_dir.glob("batch_*.md")]:
        old.unlink()
    for n, batch in enumerate(batches, start=1):
        name = f"{n:03d}"
        payload = {
            "batch": name,
            "suttas": [{"uid": t.uid, "title": t.title, "text": t.text} for t in batch],
        }
        (in_dir / f"batch_{name}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=1)
        )
        (in_dir / f"batch_{name}.md").write_text(readable_batch(name, payload["suttas"]))


def readable_batch(name: str, suttas: list[dict[str, str]]) -> str:
    """The batch as plain text on short lines, for the writer to read in full."""
    out = [f"Batch {name}: {len(suttas)} suttas. The check reads batch_{name}.json.", ""]
    for sutta in suttas:
        out.append(f"=== {sutta['uid']} · {sutta['title']} ===")
        for line in sutta["text"].splitlines():
            out.extend(textwrap.wrap(line, READ_WIDTH, break_on_hyphens=False) or [""])
        out.append("")
    return "\n".join(out) + "\n"


def render_readable(in_dir: Path = IN_DIR) -> int:
    """Write the readable copy of every batch file already on disk; returns how many."""
    paths = sorted(in_dir.glob("batch_*.json"))
    for path in paths:
        payload = json.loads(path.read_text())
        path.with_suffix(".md").write_text(readable_batch(payload["batch"], payload["suttas"]))
    return len(paths)


def load_batch_texts(in_dir: Path = IN_DIR) -> tuple[dict[str, str], dict[str, str]]:
    """uid -> text, and uid -> the batch it sits in."""
    texts: dict[str, str] = {}
    where: dict[str, str] = {}
    for path in sorted(in_dir.glob("batch_*.json")):
        payload = json.loads(path.read_text())
        for sutta in payload["suttas"]:
            texts[sutta["uid"]] = sutta["text"]
            where[sutta["uid"]] = payload["batch"]
    return texts, where


# --- loading and checking descriptions ----------------------------------------


def load_descriptions(
    out_dir: Path = OUT_DIR, batch: Optional[str] = None
) -> tuple[list[Description], list[str]]:
    pattern = f"batch_{batch}.jsonl" if batch else "batch_*.jsonl"
    descriptions: list[Description] = []
    problems: list[str] = []
    for path in sorted(out_dir.glob(pattern)):
        for n, line in enumerate(path.read_text().splitlines(), start=1):
            if not line.strip():
                continue
            try:
                descriptions.append(Description.model_validate_json(line))
            except ValidationError as exc:
                fields = sorted(
                    {".".join(str(p) for p in e["loc"]) or "line" for e in exc.errors()}
                )
                problems.append(f"{path.name}:{n}: invalid ({', '.join(fields)})")
    return descriptions, problems


def _near_copy(phrases: list[str], eval_questions: list[str]) -> bool:
    for phrase in phrases:
        for question in eval_questions:
            if (
                difflib.SequenceMatcher(None, _normal(phrase), _normal(question)).ratio()
                >= NEAR_COPY_RATIO
            ):
                return True
    return False


def check_descriptions(
    descriptions: list[Description],
    texts: dict[str, str],
    eval_questions: list[str],
    require_complete: bool = False,
) -> list[str]:
    """Problems that stop a load. Eval questions are compared, never printed."""
    problems: list[str] = []
    counts = Counter(d.uid for d in descriptions)
    for uid, n in sorted(counts.items()):
        if n > 1:
            problems.append(f"{uid}: described twice")
    for d in descriptions:
        text = texts.get(d.uid)
        if text is None:
            problems.append(f"{d.uid}: not a sutta in the batches")
            continue
        haystack = _normal(text)
        for quote in d.quotes:
            if _normal(quote) not in haystack:
                problems.append(f"{d.uid}: quote not found in the sutta: {quote!r}")
        if any(CRISIS.search(phrase) for phrase in d.helps_with + d.questions):
            problems.append(
                f"{d.uid}: crisis wording in helps_with or questions; describe what happens "
                "in the text instead (prompt rule 7)"
            )
        if _near_copy(d.questions + d.helps_with, eval_questions):
            problems.append(
                f"{d.uid}: a question or problem nearly copies an eval question; rewrite it"
            )
    if require_complete:
        missing = len(set(texts) - set(counts))
        if missing:
            problems.append(f"{missing} suttas have no description yet")
    return problems


def missing_by_batch(
    where: dict[str, str], descriptions: list[Description]
) -> dict[str, list[str]]:
    done = {d.uid for d in descriptions}
    out: dict[str, list[str]] = defaultdict(list)
    for uid, batch in where.items():
        if uid not in done:
            out[batch].append(uid)
    return dict(sorted(out.items()))


def eval_questions(eval_dir: Path = EVAL_DIR) -> list[str]:
    """Every eval question in the repo, for the near-copy check only."""
    from evals.dataset import load_dataset

    return [row.question for path in sorted(eval_dir.glob("*.jsonl")) for row in load_dataset(path)]


# --- what gets embedded --------------------------------------------------------


def card_text_v1(
    title: Optional[str], pali_title: Optional[str], blurb: Optional[str], d: Description
) -> str:
    """The searchable card: names and blurb, then the description in canonical and everyday words.

    Audience and setting help a reader interpret the sutta, not find it, so they stay out.
    """
    head = " / ".join(p for p in (title, pali_title) if p)
    parts = [
        head,
        blurb,
        d.gist,
        "Teaches: " + "; ".join(d.teaches),
        f"Practice: {d.practice}" if d.practice else None,
        "Helps with: " + "; ".join(d.helps_with),
        "Answers: " + " ".join(d.questions),
    ]
    return "\n\n".join(p for p in parts if p)


def upsert_descriptions(session: Any, descriptions: list[Description]) -> dict[str, int]:
    """Add new descriptions and refresh changed ones. Flushes; the caller commits.

    Reads every card and description in two queries: one round trip per row is what
    made ingestion slow on Neon. A description whose sutta has no card is skipped.
    """
    from sqlalchemy import select

    from db.schema import SuttaCard, SuttaDescription

    names = {
        uid: (title, pali, blurb)
        for uid, title, pali, blurb in session.execute(
            select(SuttaCard.uid, SuttaCard.title, SuttaCard.pali_title, SuttaCard.blurb)
        )
    }
    existing = {row.uid: row for row in session.scalars(select(SuttaDescription))}
    counts = {"added": 0, "updated": 0, "no_card": 0}
    for d in descriptions:
        if d.uid not in names:
            counts["no_card"] += 1
            continue
        values = {
            "fields": d.model_dump(exclude={"uid", "model_version"}),
            "card_text": card_text_v1(*names[d.uid], d),
            "model_version": d.model_version,
        }
        current = existing.get(d.uid)
        if current is None:
            session.add(SuttaDescription(uid=d.uid, reviewed=False, **values))
            counts["added"] += 1
        else:
            for name, value in values.items():
                setattr(current, name, value)
            counts["updated"] += 1
    session.flush()
    return counts


# --- review ---------------------------------------------------------------------


def review_markdown(
    descriptions: list[Description], texts: dict[str, str], n: int, seed: int = 7
) -> str:
    picked = random.Random(seed).sample(descriptions, min(n, len(descriptions)))
    lines = [
        "# Sutta descriptions to review",
        "",
        f"{len(picked)} of {len(descriptions)}, picked at random.",
        "",
    ]
    for d in sorted(picked, key=lambda x: x.uid):
        words = texts.get(d.uid, "").split()
        opening = " ".join(words[:80]) + (" …" if len(words) > 80 else "")
        lines += [
            f"## {d.uid}",
            "",
            f"> {opening}",
            "",
            f"- **Gist:** {d.gist}",
            f"- **Teaches:** {'; '.join(d.teaches)}",
            f"- **Practice:** {d.practice or '—'}",
            f"- **Audience / setting:** {d.audience} / {d.setting}",
            f"- **Helps with:** {'; '.join(d.helps_with)}",
            f"- **Questions:** {' | '.join(d.questions)}",
            f"- **Cautions:** {d.cautions or '—'}",
            "- **Quotes:** " + " | ".join(f"“{q}”" for q in d.quotes),
            "",
        ]
    return "\n".join(lines)


# --- CLI ------------------------------------------------------------------------


def main(argv: Optional[list[str]] = None) -> int:  # pragma: no cover - thin CLI
    parser = argparse.ArgumentParser(description="Describe every sutta")
    parser.add_argument("step", choices=["prepare", "render", "todo", "check", "review"])
    parser.add_argument("--batch", help="only this batch, e.g. 007")
    parser.add_argument(
        "--complete", action="store_true", help="also fail if any sutta is undescribed"
    )
    parser.add_argument("--n", type=int, default=20, help="how many to review")
    args = parser.parse_args(argv)

    if args.step == "prepare":
        corpus, problems = read_corpus(CorpusManifest.load(MANIFEST))
        if problems:
            print("\n".join(problems[:20]))
            print(f"{len(problems)} drift problems; the corpus no longer matches {MANIFEST}")
            return 1
        ordered = sorted(corpus.values(), key=lambda t: t.document_id)
        batches = plan_batches(ordered)
        write_batches(batches)
        words = sum(t.words for t in ordered)
        print(f"{len(ordered)} suttas, {words} words -> {len(batches)} batches in {IN_DIR}")
        return 0

    if args.step == "render":
        print(f"wrote {render_readable()} readable copies in {IN_DIR}")
        return 0

    texts, where = load_batch_texts()
    if not texts:
        print(f"no batch files in {IN_DIR}; run prepare first")
        return 1
    descriptions, problems = load_descriptions(batch=args.batch)

    if args.step == "todo":
        todo = missing_by_batch(where, descriptions)
        for batch, uids in todo.items():
            print(f"batch {batch}: {len(uids)} to describe")
        print(f"{sum(len(u) for u in todo.values())} suttas left in {len(todo)} batches")
        return 0

    if args.step == "review":
        REVIEW_PATH.write_text(review_markdown(descriptions, texts, args.n))
        print(f"wrote {REVIEW_PATH}")
        return 0

    if args.batch:
        texts = {uid: t for uid, t in texts.items() if where[uid] == args.batch}
    problems += check_descriptions(
        descriptions, texts, eval_questions(), require_complete=args.complete
    )
    print("\n".join(problems) if problems else "clean")
    print(f"{len(descriptions)} descriptions checked, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
