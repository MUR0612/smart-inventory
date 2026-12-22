"""Who may talk to this local application: exact Host and Origin rules.

This protects against other web sites and DNS rebinding. It is not
authentication: any program on this computer can send the same headers.
"""

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from app.api.responses import error_response
from app.core.errors import AppError, ErrorCode

_SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def is_api_path(path: str) -> bool:
    segments = [segment for segment in path.split("/") if segment]
    return bool(segments) and segments[0].lower() == "api"


def check_request(scope: Scope, allowed_hosts: frozenset[str]) -> None:
    headers = Headers(scope=scope)
    hosts = [value.lower() for value in headers.getlist("host")]
    if not scope["path"].startswith("/") or len(hosts) != 1 or hosts[0] not in allowed_hosts:
        raise AppError(400, ErrorCode.BAD_REQUEST, "The request address is not valid.")

    origins = headers.getlist("origin")
    same_origin = origins == [f"http://{hosts[0]}"]
    fetch_site = headers.getlist("sec-fetch-site")
    if scope["method"] not in _SAFE_METHODS:
        # A browser always names the origin of a write, so a missing one is not
        # accepted either. Local command-line clients send the Origin themselves.
        allowed = same_origin and fetch_site in ([], ["same-origin"])
    elif is_api_path(scope["path"]):
        allowed = (not origins or same_origin) and fetch_site in ([], ["same-origin"], ["none"])
    else:
        allowed = True  # opening the application from a link elsewhere is fine
    if not allowed:
        raise AppError(403, ErrorCode.REQUEST_ORIGIN_NOT_ALLOWED, "This request is not allowed from its origin.")


class RequestPolicy:
    def __init__(self, app: ASGIApp, allowed_hosts: frozenset[str]):
        self.app = app
        self.allowed_hosts = allowed_hosts

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            try:
                check_request(scope, self.allowed_hosts)
            except AppError as error:
                # Close: an unread body must not be parsed as the next request.
                await error_response(error, {"Connection": "close"})(scope, receive, send)
                return
        await self.app(scope, receive, send)
