"""Accept JSON bodies only, and stop reading as soon as one is too large.

Two routes are exceptions, each for its own type and nothing else: the upload of an import file takes
multipart/form-data, and the upload of a cover image takes the picture itself.
"""

import re
from email.message import Message as HeaderParser

from starlette.datastructures import Headers
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.error_handlers import http_error
from app.api.responses import error_response
from app.services import images
from app.services.exchange.readers import MAX_FILE_BYTES, file_too_large

MAX_JSON_BYTES = 1024 * 1024
# The choices for 10,000 rows need more than an ordinary request.
MAX_IMPORT_JSON_BYTES = 4 * 1024 * 1024
COVER_PATH = re.compile(r"/api/v1/models/[^/]+/cover")
UPLOAD_PATH = "/api/v1/imports/sessions"
# Room for the multipart envelope around a file of the largest allowed size.
MAX_UPLOAD_BYTES = MAX_FILE_BYTES + 64 * 1024


def _is_json(content_type: str | None) -> bool:
    parsed = HeaderParser()
    parsed["content-type"] = content_type or "missing/missing"
    return parsed.get_content_type() == "application/json" and parsed.get_content_charset("utf-8") == "utf-8"


def _is_multipart(content_type: str | None) -> bool:
    parsed = HeaderParser()
    parsed["content-type"] = content_type or "missing/missing"
    return parsed.get_content_type() == "multipart/form-data"


def _is_picture(content_type: str | None) -> bool:
    parsed = HeaderParser()
    parsed["content-type"] = content_type or "missing/missing"
    return parsed.get_content_type() in images.CONTENT_TYPES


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
        upload = scope["method"] == "POST" and scope["path"] == UPLOAD_PATH
        limit, accepted = self.limit, _is_json
        if upload:
            limit, accepted = MAX_UPLOAD_BYTES, _is_multipart
        elif scope["path"].startswith(f"{UPLOAD_PATH}/"):
            limit = max(limit, MAX_IMPORT_JSON_BYTES)
        cover = scope["method"] == "PUT" and COVER_PATH.fullmatch(scope["path"]) is not None
        if cover:
            limit, accepted = images.MAX_UPLOAD_BYTES, _is_picture
        too_large = file_too_large() if upload or cover else http_error(413)
        wrong_type = images.unsupported_image() if cover else http_error(415)

        rejected = None
        if declared or "transfer-encoding" in headers:
            if not accepted(headers.get("content-type")) or headers.get("content-encoding", "identity") != "identity":
                rejected = wrong_type
            elif declared > limit:
                rejected = too_large
        if rejected:
            await error_response(rejected, {"Connection": "close"})(scope, receive, send)
            return

        received = 0

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > limit:
                raise too_large if upload or cover else HTTPException(413)
            return message

        await self.app(scope, limited_receive, send)
