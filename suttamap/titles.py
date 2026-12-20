"""SuttaCentral title lookup. A topic alone (e.g. mindfulness) isn't a citation."""

import json
import re
import unicodedata
from collections import defaultdict
from functools import cache
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data" / "suttamap"
UID = re.compile(r"\b(dn|mn|sn|an|ud|iti|dhp|snp|thag|thig)\s*(\d+(?:\.\d+)*(?:-\d+)?)\b")


def normalize(value: str) -> str:
    folded = unicodedata.normalize("NFD", value.casefold())
    return "".join(ch for ch in folded if not unicodedata.combining(ch))


@cache
def titles() -> dict[str, tuple[str, str]]:
    rows = map(json.loads, (DATA / "titles.jsonl").read_text().splitlines())
    return {r["uid"]: (r["title"] or "", r["pali_title"] or "") for r in rows}


@cache
def _aliases() -> dict[str, set[str]]:
    aliases: dict[str, set[str]] = defaultdict(set)
    for uid, (english, pali) in titles().items():
        if pali:
            aliases[normalize(pali).removesuffix("sutta").replace(" ", "")].add(uid)
        if english:
            aliases[normalize(english).removeprefix("the ").replace(" ", "")].add(uid)
    # A few conventional names are ambiguous across collections. IDs always win.
    aliases["satipatthana"] = {"mn10"}
    aliases["anapanasati"] = {"mn118"}
    aliases["anapanassati"] = {"mn118"}
    return aliases


def references(question: str) -> set[str]:
    """Prefer explicit IDs. Match longest title ending in 'sutta', including joined Pali."""
    question = normalize(question)
    ids = {a + b for a, b in UID.findall(question)}
    if ids:
        return ids
    words = re.findall(r"[a-z]+", question)
    for i, word in enumerate(words):
        if not word.endswith("sutta"):
            continue
        for start in range(max(0, i - 10), i + 1):
            key = "".join(words[start : i + 1]).removesuffix("sutta")
            if key and key in _aliases():
                ids.update(_aliases()[key])
                break
    return ids


def sutta_label(uid: str, source_title: str | None) -> str:
    """Keep the translation's own title alongside its canonical reference."""
    english, pali = titles().get(uid, ("", ""))
    reference = re.sub(r"^([A-Z]+)(?=\d)", r"\1 ", uid.upper())
    return " · ".join(
        dict.fromkeys(part for part in (reference, source_title or english, pali) if part)
    )
