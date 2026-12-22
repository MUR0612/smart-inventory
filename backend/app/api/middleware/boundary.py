"""Outermost layer: correlation ID, security headers, access log, last-resort 500."""

import logging
import time

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.error_handlers import internal_error
from app.api.responses import error_response
from app.core.logging import log_event
from app.core.request_context import choose_request_id, request_id

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; "
        "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    # Not "no-referrer": browsers would then send "Origin: null" on our own forms.
    "Referrer-Policy": "same-origin",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


class RequestBoundary:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        current = choose_request_id(Headers(scope=scope).get("x-request-id"))
        token = request_id.set(current)
        started_at = time.perf_counter()
        status: int | None = None

        async def send_with_headers(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers.update({**SECURITY_HEADERS, "X-Request-ID": current})
                headers.setdefault("Cache-Control", "no-store")
            await send(message)

        try:
            try:
                await self.app(scope, receive, send_with_headers)
            except Exception as exc:  # not re-raised: the server would log the full traceback
                log_event(logging.ERROR, "unhandled_exception", exc=exc, route=_route(scope))
                if status is None:
                    await error_response(internal_error())(scope, receive, send_with_headers)
            log_event(
                logging.INFO,
                "request",
                method=_method(scope),
                route=_route(scope),
                status=status,
                duration_ms=round((time.perf_counter() - started_at) * 1000, 1),
            )
        finally:
            request_id.reset(token)


def _route(scope: Scope) -> str:
    """The route template. The real path and query string can contain user data."""
    return getattr(scope.get("route"), "path", None) or scope.get("dcms.route", "unmatched")


def _method(scope: Scope) -> str:
    known = ("GET", "HEAD", "POST", "PATCH", "DELETE", "PUT", "OPTIONS")
    return scope["method"] if scope["method"] in known else "OTHER"
