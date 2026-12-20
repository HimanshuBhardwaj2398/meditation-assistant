"""Only Uvicorn resolves proxy headers. Trust the direct Caddy peer in Compose."""

from collections import OrderedDict
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from threading import Lock
from typing import Annotated

from fastapi import Depends, HTTPException, Request

from config.settings import APISettings
from core.limits import TokenBucket
from observability.langfuse import metadata_only
from retrieval.query import KeywordFallback, keyword_fallback

# Each request here costs a language-model call, so they share the slower rate.
MODEL_ROUTES = {"/v1/chat", "/v1/answer"}


class Limits:
    def __init__(self, settings: APISettings):
        self.settings = settings
        self.clients: OrderedDict[tuple[str, str], TokenBucket] = OrderedDict()
        self.day = datetime.now(UTC).date()
        self.used = 0
        self.lock = Lock()

    def check_client(self, request: Request) -> None:
        if request.method == "GET":
            kind, rate = "read", self.settings.read_rpm
        elif request.url.path.rstrip("/") in MODEL_ROUTES:
            kind, rate = "model", self.settings.chat_rpm
        else:
            kind, rate = "search", self.settings.search_rpm
        key = (kind, request.client.host if request.client else "unknown")
        with self.lock:
            if key not in self.clients:
                if len(self.clients) >= 10000:
                    self.clients.popitem(last=False)
                self.clients[key] = TokenBucket(rate)
            self.clients.move_to_end(key)
            retry = self.clients[key].retry_after()
        if retry:
            raise HTTPException(429, "Too many requests.", headers={"Retry-After": str(retry)})

    def reserve_turn(self) -> None:
        """Count generation requests, including failed ones. Chat may use multiple calls."""
        with self.lock:
            today = datetime.now(UTC).date()
            if today != self.day:
                self.day, self.used = today, 0
            if self.used >= self.settings.daily_llm_limit:
                raise HTTPException(503, "Daily answer limit reached. Try again tomorrow.")
            self.used += 1


async def check_request(request: Request) -> AsyncIterator[None]:
    request.app.state.limits.check_client(request)
    # Worker threads and the streaming agent inherit a reference to this turn's flag.
    private = metadata_only.set(bool(request.app.state.limits.settings.web_origin))
    token = keyword_fallback.set(KeywordFallback())
    try:
        yield
    finally:
        keyword_fallback.reset(token)
        metadata_only.reset(private)


def get_limits(request: Request) -> Limits:
    return request.app.state.limits


LimitsDep = Annotated[Limits, Depends(get_limits)]
