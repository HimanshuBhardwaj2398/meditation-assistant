"""Cheap, trustworthy links between suttas.

parallel     - SuttaCentral's parallels data (CC0)
same_formula - suttas sharing a near-duplicate passage (atlas/pericopes.py families)
next_step    - the canon's own sequences, hand-written in sequences.yaml

Symmetric kinds are stored once, as (smaller uid, larger uid); readers match both
columns. next_step is directional.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from itertools import combinations
from typing import Optional

from sqlalchemy import delete
from sqlalchemy.orm import Session

from db.schema import SuttaLink
from suttamap.curated import SequenceDef

PARALLELS_URL = (
    "https://raw.githubusercontent.com/suttacentral/sc-data/main/relationship/parallels.json"
)
MAX_FAMILY_SUTTAS = 12  # a "formula" shared by more suttas than this is boilerplate, not a link

LinkRow = tuple[str, str, Optional[str]]  # (src_uid, dst_uid, source_id)


def ref_uid(ref: str) -> str:
    return ref.lstrip("~").split("#", 1)[0]


def parallel_pairs(entries: list[dict], corpus_uids: set[str]) -> set[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()
    for entry in entries:
        refs = entry.get("parallels")
        if not refs:
            continue
        uids = sorted({ref_uid(r) for r in refs} & corpus_uids)
        pairs.update(combinations(uids, 2))
    return pairs


def formula_pairs(
    labels: Sequence[int],
    sutta_uids: Sequence[Optional[str]],
    corpus_uids: set[str],
    max_family_suttas: int = MAX_FAMILY_SUTTAS,
) -> set[tuple[str, str]]:
    members: dict[int, set[str]] = defaultdict(set)
    for label, uid in zip(labels, sutta_uids, strict=True):
        if uid is not None and uid in corpus_uids:
            members[int(label)].add(uid)
    pairs: set[tuple[str, str]] = set()
    for uids in members.values():
        if 2 <= len(uids) <= max_family_suttas:
            pairs.update(combinations(sorted(uids), 2))
    return pairs


def sequence_links(sequences: Iterable[SequenceDef]) -> set[tuple[str, str, str]]:
    return {(a, b, seq.source_id) for seq in sequences for a, b in zip(seq.steps, seq.steps[1:])}


def write_links(session: Session, kind: str, links: Iterable[LinkRow]) -> int:
    """Replace every link of one kind. Flushes; the caller commits."""
    session.execute(delete(SuttaLink).where(SuttaLink.kind == kind))
    rows = [
        SuttaLink(src_uid=src, dst_uid=dst, kind=kind, source_id=source)
        for src, dst, source in sorted(set(links), key=lambda r: (r[0], r[1]))
    ]
    session.add_all(rows)
    session.flush()
    return len(rows)
