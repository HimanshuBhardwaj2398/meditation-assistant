"""Resolve a named discourse before ranking passages within it."""

import re
from dataclasses import replace

from sqlalchemy import select

from db.database import Database
from db.schema import Chunk, Document, DocumentStatus
from observability.execution import step
from retrieval.query import SearchResult
from retrieval.utils import extract_header_paths
from suttamap.titles import normalize, references

ORDINALS = "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth".split()
SECTION = r"(?:step|section|part|foundation|chapter)"
NUMBER = r"(\d+(?:\.\d+)*|" + "|".join(ORDINALS) + r")"


def section_number(question: str) -> str | None:
    match = re.search(rf"\b{SECTION}\s*#?{NUMBER}\b", question) or re.search(
        rf"\b{NUMBER}(?:st|nd|rd|th)?\s+{SECTION}\b", question
    )
    if not match:
        return None
    value = match[1]
    return str(ORDINALS.index(value) + 1) if value in ORDINALS else value


def unspecified_step(question: str) -> bool:
    """A standalone step request in Ask has no previous conversation to refer to."""
    q = normalize(question)
    return bool(
        section_number(q)
        and re.search(
            rf"\b(?:{SECTION}\s*#?{NUMBER}|{NUMBER}(?:st|nd|rd|th)?\s+{SECTION})[?.! ]*$", q
        )
        and not re.search(r"\b(?:in|of|for|from|on)\b", q)
    )


def _breathing_step(chunks: list[SearchResult], number: str) -> list[SearchResult]:
    """Sujato's MN 118 has paired instructions in prose, without numbered headings."""
    if not number.isdigit() or not 1 <= int(number) <= 16:
        return []
    pattern = re.compile(
        r"‘I(?:’m breathing|’ll breathe) in [^’]+’[^‘]*‘I(?:’m breathing|’ll breathe) out [^’]+’"
    )
    for chunk in chunks:
        pairs = pattern.findall(chunk.text)
        if len(pairs) == 16:
            return [
                replace(
                    chunk,
                    text=pairs[int(number) - 1],
                    metadata={
                        **chunk.metadata,
                        "all_header_paths": [f"Breathing practice · Step {number}"],
                    },
                )
            ]
    return []


def select_passages(chunks: list[SearchResult], uid: str, question: str) -> list[SearchResult]:
    q = normalize(question)
    number = section_number(q)
    if uid == "mn118" and number and re.search(r"\bstep\b", q):
        return _breathing_step(chunks, number)

    # Keep the opening and the first passage of each main section ahead of repeats.
    first: list[SearchResult] = []
    rest: list[SearchResult] = []
    seen: set[str] = set()
    matches = []
    terms = set(re.findall(r"[a-z]{3,}", q)) - {
        "what",
        "the",
        "teach",
        "did",
        "does",
        "this",
        "that",
        "and",
        "about",
        "how",
        "summarize",
        "summarise",
        "sutta",
        "explain",
        "section",
        "step",
        "observing",
    }
    for chunk in chunks:
        paths = extract_header_paths(chunk.metadata)
        headings = []
        for path in paths:
            parts = path.split(" > ")
            if len(parts) > 1:
                headings.extend(parts[1:])
            elif re.match(r"^\d+[. ]", path):
                headings.append(path)
        if number:
            selected = [h for h in headings if re.match(rf"^{re.escape(number)}(?:\.|\s|$)", h)]
            if selected:
                matches.append(chunk)
            continue
        main = headings[0] if headings else ""
        (rest if main in seen else first).append(chunk)
        seen.add(main)
        if terms.intersection(re.findall(r"[a-z]+", normalize(" ".join(headings)))):
            matches.append(chunk)
    if number or matches:
        return matches
    if len(first) == 1 and len(chunks) > 1:
        # Unsectioned prose can still mention a requested topic in the body.
        def overlap(chunk: SearchResult) -> int:
            return len(terms.intersection(re.findall(r"[a-z]+", normalize(chunk.text))))

        return sorted(chunks, key=overlap, reverse=True)
    return first + rest


class SuttaLookup:
    name = "sutta_lookup"
    score_meaning = "Passages from the named sutta, selected by heading and reading order."

    def __init__(self, database: Database):
        self.database = database

    def retrieve(self, query: str, k: int = 5) -> list[SearchResult]:
        with step("resolve") as event:
            refs = references(query)
            event.count = len(refs)
        if len(refs) != 1:
            return []
        uid = next(iter(refs))
        doc = (
            select(Document.id)
            .where(
                Document.status == DocumentStatus.COMPLETED,
                Document.doc_metadata["uid"].as_string() == uid,
            )
            .order_by(Document.id)
            .limit(1)
            .scalar_subquery()
        )
        stmt = (
            select(Chunk, Document.title)
            .join(Document)
            .where(Chunk.document_id == doc.correlate(None))
            .order_by(Chunk.chunk_index)
        )
        with step("load_text") as event:
            with self.database.session_scope() as session:
                chunks = [
                    SearchResult(
                        text=c.chunk_text,
                        chunk_uuid=c.uuid,
                        document_id=c.document_id,
                        source_title=title,
                        chunk_index=c.chunk_index,
                        metadata={**(c.chunk_metadata or {}), "uid": uid, "sutta_lookup": True},
                    )
                    for c, title in session.execute(stmt)
                ]
            event.count = len(chunks)
        with step("sections") as event:
            chosen = select_passages(chunks, uid, query)
            event.count = min(k, len(chosen))
        return [replace(c, rank=i) for i, c in enumerate(chosen[:k], 1)]
