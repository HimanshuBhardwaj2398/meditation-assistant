"""Guidance evidence: every need -> sutta pair traces back to a document.

cited_as must appear in the source's fetched text and name the entry's sutta.
Older editions number some suttas differently from SuttaCentral (a teacher's
"AN 7:58" is our an7.61), so a cited_as that names another number passes only
with a quote that proves the content. quote must appear in the sutta's own text
in the corpus. Fetched source texts
are cached in data/suttamap/build/sources/ (gitignored: refs-only sources may
not be stored in git).
"""

from __future__ import annotations

import html
import io
import re
import unicodedata
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Optional

from sqlalchemy import text

from suttamap.curated import CuratedData, Source

CITATION = re.compile(
    r"^\s*(DN|MN|SN|AN|Ud|Iti|Snp|Dhp|Thag|Thig|Kp)\s*(\d+)(?:\s*[:.]\s*(\d+))?\s*$", re.IGNORECASE
)
CONTEXT_CHARS = 250
SUTTA_TEXT_SQL = text(
    """
    SELECT string_agg(c.chunk_text, ' ' ORDER BY c.chunk_index)
      FROM chunks c JOIN documents d ON d.id = c.document_id
     WHERE d.doc_metadata->>'uid' = :uid AND d.status = 'completed'
    """
)
_PUNCT = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "—": "-", "–": "-", " ": " "})


def citation_to_uid(cited: str) -> Optional[str]:
    """'SN 46:51' -> 'sn46.51'. Styles it cannot read return None, so the check fails loudly."""
    match = CITATION.match(cited)
    if not match:
        return None
    book, first, second = match.groups()
    return f"{book.lower()}{first}" + (f".{second}" if second else "")


def _normal(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).translate(_PUNCT).lower().split())


def _find(needle: str, haystack: str) -> int:
    """Position of a citation in a text, so that 'MN 2' never matches inside 'MN 20'."""
    match = re.search(r"(?<!\w)" + re.escape(_normal(needle)) + r"(?!\d)", _normal(haystack))
    return match.start() if match else -1


def html_to_text(document: str) -> str:
    no_code = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", document)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", no_code)).split())


def pdf_to_text(data: bytes) -> str:
    from pypdf import PdfReader

    pages = PdfReader(io.BytesIO(data)).pages
    return " ".join(" ".join((page.extract_text() or "") for page in pages).split())


def _default_fetch(url: str) -> str | bytes:  # pragma: no cover - live network
    from ingestion.suttacentral import _http_session

    response = _http_session().get(url, timeout=30)
    response.raise_for_status()
    if response.content.startswith(b"%PDF"):
        return bytes(response.content)
    return str(response.text)


def source_texts(
    sources: Iterable[Source],
    cache_dir: Path,
    fetch: Callable[[str], str | bytes] = _default_fetch,
) -> dict[str, str]:
    """Each source's plain text, fetched once and cached. Web pages and PDFs both work."""
    texts: dict[str, str] = {}
    for source in sources:
        path = Path(cache_dir) / f"{source.id}.txt"
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            raw = fetch(source.url)
            path.write_text(pdf_to_text(raw) if isinstance(raw, bytes) else html_to_text(raw))
        texts[source.id] = path.read_text()
    return texts


def corpus_sutta_text(uid: str) -> str:  # pragma: no cover - needs the database
    from db.database import session_scope

    with session_scope() as session:
        return str(session.execute(SUTTA_TEXT_SQL, {"uid": uid}).scalar() or "")


def check_evidence(
    data: CuratedData, texts: dict[str, str], sutta_text: Callable[[str], Optional[str]]
) -> list[str]:
    problems: list[str] = []
    for i, entry in enumerate(data.guidance, start=1):
        where = f"guidance #{i} ({entry.need} -> {entry.sutta_uid})"
        if entry.cited_as:
            named = citation_to_uid(entry.cited_as)
            # A renumbering is allowed only when a quote (checked below) proves it.
            if named != entry.sutta_uid and not entry.quote:
                problems.append(
                    f"{where}: cited_as {entry.cited_as!r} names {named!r}, not "
                    f"{entry.sutta_uid!r}; if the source numbers it differently, add a quote "
                    f"from {entry.sutta_uid} that proves it"
                )
            source_text = texts.get(entry.source_id)
            if source_text is None:
                problems.append(f"{where}: no fetched text for source {entry.source_id!r}")
            elif _find(entry.cited_as, source_text) < 0:
                problems.append(
                    f"{where}: {entry.cited_as!r} not found in the text of {entry.source_id!r}"
                )
        if entry.quote:
            body = sutta_text(entry.sutta_uid) or ""
            if _normal(entry.quote) not in _normal(body):
                problems.append(
                    f"{where}: quote not found in {entry.sutta_uid}'s text in the corpus"
                )
    return problems


def review_markdown(data: CuratedData, texts: dict[str, str]) -> str:
    """A review copy with the source's own words around each citation. Never commit it."""
    lines = ["# Guidance review (local only: holds refs-only source text)", ""]
    for i, entry in enumerate(data.guidance, start=1):
        lines += [
            f"## {i}. {entry.need} -> {entry.sutta_uid} ({entry.role}, {entry.source_id})",
            f"- Note: {entry.note}",
        ]
        if entry.cited_as and entry.source_id in texts:
            normal = _normal(texts[entry.source_id])
            at = _find(entry.cited_as, texts[entry.source_id])
            if at >= 0:
                lines.append(
                    f"- Source: …{normal[max(0, at - CONTEXT_CHARS) : at + CONTEXT_CHARS]}…"
                )
        if entry.quote:
            lines.append(f'- Quote: "{entry.quote}"')
        lines.append("")
    return "\n".join(lines)
