"""The running application container, over real sockets."""

import json
import os
import re
import socket

import pytest

PORT = os.environ.get("DCMS_PUBLIC_PORT", "8080")
HOST = f"127.0.0.1:{PORT}"
ORIGIN = f"http://{HOST}"
HEALTH = "/api/v1/system/health"


def send(raw: str | bytes) -> tuple[int, dict[str, str], bytes]:
    """Send exact bytes and read one response until the server closes or completes it."""
    with socket.create_connection(("app", 8000), timeout=10) as connection:
        connection.sendall(raw.encode() if isinstance(raw, str) else raw)
        reader = connection.makefile("rb")
        status = int(reader.readline().split()[1])
        headers = {}
        while line := reader.readline().strip():
            name, _, value = line.decode().partition(":")
            headers[name.lower()] = value.strip()
        return status, headers, reader.read(int(headers.get("content-length", 0)))


def request(method: str, target: str, *lines: str, host: str | None = HOST, body: str = "") -> str:
    head = [f"{method} {target} HTTP/1.1", *([f"Host: {host}"] if host is not None else []), *lines]
    return "\r\n".join(head) + "\r\n\r\n" + body


@pytest.mark.tc("TC-ARC-001", "TC-API-001")
def test_ready():
    status, headers, body = send(request("GET", HEALTH))
    assert status == 200
    assert json.loads(body) == {"status": "ok", "checks": {"database": "up", "schema_version": "ok"}}
    assert "server" not in headers


@pytest.mark.tc("TC-SEC-009")
@pytest.mark.parametrize(
    ("lines", "host", "status"),
    [
        ([], f"localhost:{PORT}", 200),
        ([], "evil.example", 400),
        ([], f"evil.example:{PORT}", 400),
        ([], "localhost", 400),
        ([], "app:8000", 400),
        ([], None, 400),
        ([f"Host: {HOST}"], HOST, 400),
        (["X-Forwarded-Host: evil.example"], HOST, 200),
    ],
)
def test_host_rules(lines, host, status):
    assert send(request("GET", HEALTH, *lines, host=host))[0] == status


@pytest.mark.tc("TC-SUP-M201-007")
def test_absolute_form_target():
    assert send(request("GET", f"http://{HOST}{HEALTH}"))[0] == 400


@pytest.mark.tc("TC-SEC-010", "TC-SUP-M201-001", "TC-SUP-M201-002", "TC-SUP-M201-004")
@pytest.mark.parametrize(
    ("lines", "status"),
    [
        ([f"Origin: {ORIGIN}"], 405),  # accepted by the origin rules; the route is read-only
        ([f"Origin: {ORIGIN}", "Sec-Fetch-Site: same-origin"], 405),
        ([], 403),
        (["Origin: null"], 403),
        (["Origin: https://evil.example"], 403),
        (["Origin: http://localhost:3000"], 403),
        ([f"Origin: http://localhost:{PORT}"], 403),
        ([f"Origin: {ORIGIN}", "Origin: https://evil.example"], 403),
        ([f"Origin: {ORIGIN}", "Sec-Fetch-Site: cross-site"], 403),
    ],
)
def test_origin_rules(lines, status):
    for method in ("POST", "DELETE"):
        assert send(request(method, HEALTH, *lines))[0] == status


@pytest.mark.tc("TC-SUP-M201-003")
def test_cross_site_multipart_is_answered_without_waiting_for_the_body():
    # 20 MB are announced and never sent, so an answer proves nothing was read.
    status, headers, _ = send(
        request(
            "POST",
            HEALTH,
            "Origin: https://evil.example",
            "Content-Type: multipart/form-data; boundary=x",
            "Content-Length: 20000000",
        )
    )
    assert (status, headers["connection"]) == (403, "close")


@pytest.mark.tc("TC-SEC-011", "TC-SUP-M201-006")
def test_cross_origin_reads_and_preflight():
    for method, lines in (
        ("GET", ["Origin: https://evil.example"]),
        ("GET", ["Sec-Fetch-Site: same-site"]),
        ("OPTIONS", ["Origin: https://evil.example", "Access-Control-Request-Method: POST"]),
    ):
        status, headers, _ = send(request(method, HEALTH, *lines))
        assert status == 403
        assert not [name for name in headers if name.startswith("access-control")]


@pytest.mark.tc("TC-SEC-016", "TC-SUP-M201-008")
def test_declared_oversize_body():
    status, _, body = send(
        request("POST", HEALTH, f"Origin: {ORIGIN}", "Content-Type: application/json", "Content-Length: 99999999")
    )
    assert (status, json.loads(body)["error"]["code"]) == (413, "PAYLOAD_TOO_LARGE")


@pytest.mark.tc("TC-SEC-012", "TC-SUP-M201-009")
def test_headers_and_unknown_routes():
    json_type, page = "application/json", "text/html; charset=utf-8"
    for target, expected, kind in ((HEALTH, 200, json_type), ("/api/v1/nope", 404, json_type), ("/", 200, page),
                                   ("/collection", 200, page), ("/assets/nope.js", 404, json_type)):  # fmt: skip
        status, headers, _ = send(request("GET", target, "Accept: text/html"))
        assert (status, headers["content-type"]) == (expected, kind)
        assert headers["content-security-policy"].startswith("default-src 'none'")
        assert re.fullmatch(r"[0-9a-f]{32}", headers["x-request-id"])


@pytest.mark.tc("TC-CRUD-001", "TC-API-001")
def test_item_life_over_the_network():
    def exchange(method, target, payload=None):
        body = json.dumps(payload) if payload is not None else ""
        lines = [
            f"Origin: {ORIGIN}",
            *(["Content-Type: application/json", f"Content-Length: {len(body)}"] if body else []),
        ]
        status, _, answer = send(request(method, f"/api/v1{target}", *lines, body=body))
        return status, json.loads(answer) if answer else None

    unique = os.urandom(4).hex()
    brand = exchange("POST", "/car-brands", {"name": f"Brand {unique}"})[1]
    maker = exchange("POST", "/manufacturers", {"name": f"Maker {unique}"})[1]
    fields = {"car_brand_id": brand["id"], "model_manufacturer_id": maker["id"], "model_name": "Synthetic"}
    status, item = exchange("POST", "/models", fields)
    assert (status, item["revision"]) == (201, "1")
    path = f"/models/{item['id']}"
    status, edited = exchange("PATCH", path, {"expected_revision": "1", "color": "Red"})
    assert (status, edited["revision"]) == (200, "2")
    assert exchange("DELETE", f"{path}?expected_revision=2&confirm=true") == (204, None)
    assert exchange("GET", path)[0] == 404
    for name, entry in (("car-brands", brand), ("manufacturers", maker)):
        target = f"/{name}/{entry['id']}?expected_updated_at={entry['updated_at']}&confirm=true"
        assert exchange("DELETE", target)[0] == 204
