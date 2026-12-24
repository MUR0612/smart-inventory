"""Call an ASGI application with exact headers and body chunks, without a server."""

import asyncio
import json
from dataclasses import dataclass, field
from typing import Any

HOST = "127.0.0.1:8080"
ORIGIN = f"http://{HOST}"


@dataclass
class Result:
    status: int = 0
    headers: list[tuple[str, str]] = field(default_factory=list)
    body: bytes = b""
    chunks_read: int = 0

    def header(self, name: str) -> str | None:
        values = [value for key, value in self.headers if key == name.lower()]
        assert len(values) <= 1, f"duplicate {name}"
        return values[0] if values else None

    def json(self) -> Any:
        return json.loads(self.body)

    @property
    def code(self) -> str:
        return self.json()["error"]["code"]


def call(
    app,
    method: str,
    target: str,
    headers: dict[str, str] | list[tuple[str, str]] | None = None,
    chunks: list[bytes | None] | None = None,
    host: str | None = HOST,
    timeout: float = 20,
) -> Result:
    """``None`` in ``chunks``: the client is gone."""
    pairs = list(headers.items()) if isinstance(headers, dict) else list(headers or [])
    if host is not None:
        pairs.insert(0, ("host", host))
    path, _, query = target.partition("?")
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "scheme": "http",
        "method": method,
        "path": path,
        "raw_path": path.encode(),
        "query_string": query.encode(),
        "root_path": "",
        "headers": [(key.lower().encode(), value.encode()) for key, value in pairs],
        "client": ("192.0.2.1", 1),
        "server": ("127.0.0.1", 8000),
        "state": {},
    }
    result = Result()
    pending = list(chunks or [b""])

    async def receive():
        if not pending:
            await asyncio.sleep(3600)
        result.chunks_read += 1
        body = pending.pop(0)
        if body is None:
            return {"type": "http.disconnect"}
        return {"type": "http.request", "body": body, "more_body": bool(pending)}

    async def send(message):
        if message["type"] == "http.response.start":
            result.status = message["status"]
            result.headers = [(key.decode().lower(), value.decode()) for key, value in message["headers"]]
        elif message["type"] == "http.response.body":
            result.body += message.get("body", b"")

    asyncio.run(asyncio.wait_for(app(scope, receive, send), timeout=timeout))
    return result


def post_json(app, target: str, payload: Any, **headers: str) -> Result:
    body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    base = {"origin": ORIGIN, "content-type": "application/json", "content-length": str(len(body))}
    return call(app, "POST", target, {**base, **{k.replace("_", "-"): v for k, v in headers.items()}}, [body])
