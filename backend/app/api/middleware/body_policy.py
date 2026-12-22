"""Accept JSON bodies only, and stop reading as soon as one is too large."""

from email.message import Message as HeaderParser

from starlette.datastructures import Headers
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.error_handlers import http_error
from app.api.responses import error_response

MAX_JSON_BYTES = 1024 * 1024


def _is_json(content_type: str | None) -> bool:
    parsed = HeaderParser()
    parsed["content-type"] = content_type or "missing/missing"
    return parsed.get_content_type() == "application/json" and parsed.get_content_charset("utf-8") == "utf-8"


class BodyPolicy:
    def __init__(self, app: ASGIApp, limit: int = MAX_JSON_BYTES):
        self.app = app
        self.limit = limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        declared = int(headers.get("content-length") or 0)  # the server has validated the syntax
        rejected = None
        if declared or "transfer-encoding" in headers:
            if not _is_json(headers.get("content-type")) or headers.get("content-encoding", "identity") != "identity":
                rejected = 415
            elif declared > self.limit:
                rejected = 413
        if rejected:
            await error_response(http_error(rejected), {"Connection": "close"})(scope, receive, send)
            return

        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > self.limit:
                raise HTTPException(413)
            return message

        await self.app(scope, limited_receive, send)
