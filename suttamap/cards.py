"""v0 sutta cards: SuttaCentral's title, blurb and difficulty for every corpus sutta. No LLM.

Blurbs are fetched once per parent (sn46 lists every SN 46 sutta), with a pause
between requests, then one request per sutta the parents did not list.
"""

from __future__ import annotations

import json
import logging
import re
import time
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from db.schema import SuttaCard
from evals.corpus import CorpusManifest

logger = logging.getLogger(__name__)

SUTTAPLEX_URL = "https://suttacentral.net/api/suttaplex/{uid}"
V0_FIELDS = ("document_id", "title", "pali_title", "blurb", "level", "card_text")


@dataclass(frozen=True)
class Blurb:
    uid: str
    title: Optional[str]
    pali_title: Optional[str]
    blurb: Optional[str]
    level: Optional[str]


def parent_uid(uid: str) -> str:
    """The suttaplex that lists this sutta: sn46.51 -> sn46, mn10 -> mn, dhp1-20 -> dhp."""
    if "." in uid:
        return uid.rsplit(".", 1)[0]
    return re.sub(r"[\d-]+$", "", uid)


def _clean(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    return " ".join(re.sub(r"<[^>]+>", " ", text).split()) or None


def parse_suttaplex(entries: list[dict]) -> dict[str, Blurb]:
    out: dict[str, Blurb] = {}
    for entry in entries:
        uid = entry.get("uid")
        if entry.get("type") != "leaf" or not uid:
            continue
        difficulty = entry.get("difficulty")
        out[uid] = Blurb(
            uid=uid,
            title=_clean(entry.get("translated_title")),
            pali_title=_clean(entry.get("original_title")),
            blurb=_clean(entry.get("blurb")),
            level=difficulty.get("name") if isinstance(difficulty, dict) else None,
        )
    return out


def _default_fetch(url: str) -> Any:  # pragma: no cover - live network
    from ingestion.suttacentral import _default_fetch_json

    return _default_fetch_json(url)


def _fetch(uid: str, fetch_json: Callable[[str], Any]) -> dict[str, Blurb]:
    try:
        payload = fetch_json(SUTTAPLEX_URL.format(uid=uid))
    except Exception as exc:  # one bad group must not sink the whole build
        logger.warning("suttaplex %s failed: %s", uid, exc)
        return {}
    return parse_suttaplex(payload if isinstance(payload, list) else [])


def fetch_blurbs(
    uids: Iterable[str],
    fetch_json: Callable[[str], Any] = _default_fetch,
    pause: float = 0.5,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Blurb]:
    wanted = sorted(set(uids))
    groups: dict[str, list[str]] = defaultdict(list)
    for uid in wanted:
        groups[parent_uid(uid)].append(uid)
    found: dict[str, Blurb] = {}
    for parent in sorted(groups):
        found.update(_fetch(parent, fetch_json))
        sleep(pause)
    for uid in [u for u in wanted if u not in found]:
        found.update(_fetch(uid, fetch_json))
        sleep(pause)
    missing = [u for u in wanted if u not in found]
    if missing:
        logger.warning("no suttaplex entry for %d suttas, e.g. %s", len(missing), missing[:5])
    return {uid: found[uid] for uid in wanted if uid in found}


def save_blurbs(blurbs: dict[str, Blurb], path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(
        json.dumps([asdict(b) for b in blurbs.values()], ensure_ascii=False, indent=1)
    )


def load_blurbs(path: str | Path) -> dict[str, Blurb]:
    return {item["uid"]: Blurb(**item) for item in json.loads(Path(path).read_text())}


def corpus_suttas(manifest: CorpusManifest) -> dict[str, tuple[int, str]]:
    """uid -> (document id, title). The lowest document id wins when a uid has several."""
    out: dict[str, tuple[int, str]] = {}
    for doc in sorted(manifest.documents, key=lambda d: d.document_id):
        if doc.sutta_uid and doc.sutta_uid not in out:
            out[doc.sutta_uid] = (doc.document_id, doc.title)
    return out


def card_text(title: Optional[str], pali_title: Optional[str], blurb: Optional[str]) -> str:
    head = " / ".join(p for p in (title, pali_title) if p)
    return "\n\n".join(p for p in (head, blurb) if p)


def build_v0_cards(corpus: dict[str, tuple[int, str]], blurbs: dict[str, Blurb]) -> list[SuttaCard]:
    cards = []
    for uid, (document_id, doc_title) in sorted(corpus.items()):
        b = blurbs.get(uid)
        title = (b.title if b else None) or doc_title
        pali = b.pali_title if b else None
        blurb = b.blurb if b else None
        cards.append(
            SuttaCard(
                uid=uid,
                document_id=document_id,
                title=title,
                pali_title=pali,
                blurb=blurb,
                level=b.level if b else None,
                card_text=card_text(title, pali, blurb),
                card_level="v0",
            )
        )
    return cards


def upsert_v0_cards(session: Session, cards: list[SuttaCard]) -> dict[str, int]:
    """Add new cards and refresh v0 ones. A deeper (v1) card is never overwritten.

    Loads every existing card in one query: one round trip per card is what made
    ingestion slow on Neon.
    """
    existing = {card.uid: card for card in session.scalars(select(SuttaCard))}
    counts = {"added": 0, "updated": 0, "kept_deeper": 0}
    for card in cards:
        current = existing.get(card.uid)
        if current is None:
            session.add(card)
            counts["added"] += 1
        elif current.card_level != "v0":
            counts["kept_deeper"] += 1
        else:
            for name in V0_FIELDS:
                setattr(current, name, getattr(card, name))
            counts["updated"] += 1
    session.flush()
    return counts
