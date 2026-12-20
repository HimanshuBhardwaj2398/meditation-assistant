"""Grounded answer synthesis on top of retrieved chunks."""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, List, Optional, Sequence

from observability.execution import step
from observability.langfuse import LangfuseTracer, get_langfuse_tracer
from retrieval.query import SearchResult
from retrieval.utils import extract_header_paths

if TYPE_CHECKING:
    from retrieval.llm_client import LLMClient


@dataclass
class AnswerCitation:
    """Chunk context supplied to the answering step."""

    label: str
    source_title: str | None
    document_id: int | None
    chunk_index: int | None
    chunk_uuid: str | None
    header_path: str | None
    excerpt: str


@dataclass
class AnswerTrace:
    """Prompt/latency metadata for answer generation."""

    model_id: str
    context_chunk_count: int
    context_char_count: int
    duration_ms: float
    langfuse_trace_id: Optional[str]
    langfuse_trace_url: Optional[str]
    system_prompt: str
    user_prompt: str


@dataclass
class AnswerResponse:
    """Grounded answer plus prompt trace."""

    query: str
    answer: str
    citations: List[AnswerCitation]
    trace: AnswerTrace


class GroundedAnswerService:
    """Synthesize an answer from retrieved chunks with inline citation labels."""

    SYSTEM_PROMPT = (
        "You answer questions using only the provided retrieved chunks from the meditation "
        "knowledge base. Cite supporting chunks inline using square bracket references like "
        "[1] or [2]. Use the exact labels provided, without line numbers or other symbols. "
        "If the retrieved evidence is insufficient, say you do not have enough "
        "evidence from the retrieved sources."
    )

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        tracer: LangfuseTracer | None = None,
        max_chunks: int | None = None,
        max_chunk_chars: int | None = None,
        max_excerpt_chars: int = 240,
    ) -> None:
        if llm_client is None:
            from retrieval.llm_client import LLMClient

            llm_client = LLMClient()
        self._llm_client = llm_client
        self._tracer = tracer or get_langfuse_tracer()
        self._max_chunks = max_chunks
        self._max_chunk_chars = max_chunk_chars
        self._max_excerpt_chars = max_excerpt_chars

    def answer(
        self,
        query: str,
        search_results: Sequence[SearchResult],
        *,
        on_token: Callable[[str], None] | None = None,
    ) -> AnswerResponse:
        """Generate a grounded answer from retrieved chunks."""
        if not query.strip():
            raise ValueError("Query must not be empty.")
        if not search_results:
            raise ValueError("Cannot synthesize an answer without search results.")

        # A named overview can cover an introduction plus four main headings.
        with step("context") as event:
            limit = self._max_chunks
            if limit is None:
                limit = 5 if search_results[0].metadata.get("sutta_lookup") else 4
            selected_results = list(search_results[:limit])
            citations = [
                self._build_citation(result, idx) for idx, result in enumerate(selected_results, 1)
            ]
            user_prompt = self._build_user_prompt(query=query, search_results=selected_results)

            event.count = len(selected_results)
        with (
            step("generate", existing_span=True),
            self._tracer.observe(
                name="retrieval.answer",
                input={
                    "query": query,
                    "context_chunk_count": len(selected_results),
                    "model_id": self._llm_client.model_id,
                },
                metadata={
                    "sources": [
                        {
                            "document_id": result.document_id,
                            "source_title": result.source_title,
                            "chunk_index": result.chunk_index,
                            "chunk_uuid": result.chunk_uuid,
                        }
                        for result in selected_results
                    ]
                },
            ) as observation,
        ):
            started = time.perf_counter()
            try:
                answer = self._llm_client.complete(
                    messages=[
                        {"role": "system", "content": self.SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.1,
                    max_tokens=1400,
                    **({"on_token": on_token} if on_token else {}),
                )
            except Exception as exc:
                observation.update(
                    output={"error": str(exc)},
                    metadata={"status": "failed", "model_id": self._llm_client.model_id},
                    status_message=str(exc),
                    model=self._llm_client.model_id,
                )
                raise

            # Some providers append invented line offsets to a valid passage number.
            # Link only known labels, preserving the model's original reference otherwise.
            answer = re.sub(
                r"【(\d+)(?:†L\d+(?:-L?\d+)?)?】",
                lambda match: f"[{match[1]}]" if 1 <= int(match[1]) <= len(citations) else match[0],
                answer,
            )
            duration_ms = (time.perf_counter() - started) * 1000
            observation.update(
                output={"answer": answer},
                metadata={"status": "completed", "context_chunk_count": len(selected_results)},
                model=self._llm_client.model_id,
                model_parameters={"temperature": 0.1, "max_tokens": 700},
            )

        return AnswerResponse(
            query=query,
            answer=answer,
            citations=citations,
            trace=AnswerTrace(
                model_id=self._llm_client.model_id,
                context_chunk_count=len(selected_results),
                context_char_count=sum(len(result.text) for result in selected_results),
                duration_ms=duration_ms,
                langfuse_trace_id=observation.trace_id,
                langfuse_trace_url=observation.trace_url,
                system_prompt=self.SYSTEM_PROMPT,
                user_prompt=user_prompt,
            ),
        )

    def _build_user_prompt(self, query: str, search_results: Sequence[SearchResult]) -> str:
        """Assemble the numbered context blocks shown to the answering model."""
        context_blocks = [
            self._build_context_block(result=result, label=idx)
            for idx, result in enumerate(search_results, start=1)
        ]
        joined_context = "\n\n".join(context_blocks)
        guidance = ""
        if any(r.metadata.get("search_facet") for r in search_results):
            guidance = (
                "Organize the answer under Practice, Examples, and Concept where relevant. "
                "Cite each part. Include only parts supported by these passages. "
                "Use examples from the text and never invent an illustration. "
            )
        elif any(r.metadata.get("sutta_label") for r in search_results):
            guidance = (
                "Name the supporting discourses in the answer. Use the supplied discourse ID, "
                "translated title and Pāli name when available, alongside the numeric citations. "
            )
        elif any(r.metadata.get("sutta_lookup") for r in search_results):
            guidance = (
                "Answer only from this discourse. Focus on the requested section or step. "
                "For an overview, cover the main themes and make clear when coverage is partial. "
                "Chunk indices are storage positions, never step numbers. "
            )
        return (
            f"Query:\n{query.strip()}\n\n"
            "Retrieved chunks:\n"
            f"{joined_context}\n\n"
            "Write a concise answer grounded only in the retrieved chunks. "
            f"{guidance}Use inline citations like [1] and [2]."
        )

    def _build_context_block(self, result: SearchResult, label: int) -> str:
        """Format a single retrieved chunk for prompt context."""
        header_paths = extract_header_paths(result.metadata)
        source_title = (
            result.metadata.get("sutta_label")
            or result.source_title
            or f"Document {result.document_id or 'unknown'}"
        )
        if result.metadata.get("sutta_lookup"):
            source_title = f"{result.metadata['uid'].upper()} · {source_title}"
        chunk_label = result.chunk_index if result.chunk_index is not None else "unknown"
        header_preview = ", ".join(header_paths[:2]) if header_paths else "(no header path)"
        chunk_text = result.text.strip()
        limit = self._max_chunk_chars
        if limit is None:
            limit = 3000 if result.metadata.get("sutta_lookup") else 1200
        if len(chunk_text) > limit:
            chunk_text = chunk_text[:limit].rstrip() + "..."

        return (
            f"[{label}] Source: {source_title}\n"
            f"Chunk index: {chunk_label}\n"
            f"Header path: {header_preview}\n"
            f"Text:\n{chunk_text}"
        )

    def _build_citation(self, result: SearchResult, label: int) -> AnswerCitation:
        """Create a citation record for UI display."""
        header_paths = extract_header_paths(result.metadata)
        excerpt = result.text.strip().replace("\n", " ")
        if len(excerpt) > self._max_excerpt_chars:
            excerpt = excerpt[: self._max_excerpt_chars].rstrip() + "..."

        return AnswerCitation(
            label=f"[{label}]",
            source_title=result.metadata.get("sutta_label") or result.source_title,
            document_id=result.document_id,
            chunk_index=result.chunk_index,
            chunk_uuid=result.chunk_uuid,
            header_path=header_paths[0] if header_paths else None,
            excerpt=excerpt,
        )
