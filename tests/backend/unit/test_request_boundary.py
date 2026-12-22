"""Failures that no normal route produces (ACC-01, B-1)."""

import asyncio

import pytest
from starlette.exceptions import HTTPException

from app.api.error_handlers import http_error
from app.api.middleware.boundary import RequestBoundary
from app.main import create_api, wrap
from support.asgi import ORIGIN, call


@pytest.mark.tc("TC-API-013")
def test_a_failure_after_the_response_started_is_logged_and_sends_nothing_more(logs):
    sent = []

    async def half_answer(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        raise RuntimeError("CANARY-after-start")

    async def receive():
        return {"type": "http.request"}

    async def send(message):
        sent.append(message["type"])

    scope = {"type": "http", "method": "GET", "path": "/", "headers": []}
    asyncio.run(RequestBoundary(half_answer)(scope, receive, send))
    assert sent == ["http.response.start"]  # no second status line on top of the first
    assert '"unhandled_exception"' in "".join(logs) and "CANARY" not in "".join(logs)


@pytest.mark.tc("TC-API-013")
def test_framework_errors_outside_the_client_range_are_internal(settings):
    assert [http_error(status).code.value for status in (400, 418, 500, 502)] == [
        "BAD_REQUEST",
        "BAD_REQUEST",
        "INTERNAL_ERROR",
        "INTERNAL_ERROR",
    ]
    api = create_api(settings)

    @api.get("/api/v1/broken")
    def broken() -> None:
        raise HTTPException(502, detail="CANARY-detail")

    result = call(wrap(api, settings), "GET", "/api/v1/broken", {"origin": ORIGIN})
    assert (result.status, result.code) == (500, "INTERNAL_ERROR")
    assert b"CANARY" not in result.body
