"""Per-request state shared by every public route."""

from collections.abc import AsyncIterator

from retrieval.query import KeywordFallback, keyword_fallback


async def check_request() -> AsyncIterator[None]:
    # Worker threads and the streaming agent inherit a reference to this turn's flag.
    token = keyword_fallback.set(KeywordFallback())
    try:
        yield
    finally:
        keyword_fallback.reset(token)
