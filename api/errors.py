"""Turn an unexpected exception into a plain 500 that still passes through CORS.

Starlette answers unhandled exceptions in its outermost layer, outside the CORS
middleware, so that 500 carries no CORS headers and a browser reports it as a CORS
error. This middleware sits inside CORS and answers first.
"""

import logging

from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger(__name__)

UNEXPECTED = "Something went wrong. Please try again."


class UnexpectedErrors:
    """Log the exception and reply 500, unless the response has already started."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = False

        async def tracked(message: Message) -> None:
            nonlocal started
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, receive, tracked)
        except Exception:
            logger.exception("Unhandled error on %s %s", scope["method"], scope["path"])
            if started:  # a stream already sent its headers; nothing valid can follow
                raise
            await JSONResponse({"detail": UNEXPECTED}, status_code=500)(scope, receive, send)
