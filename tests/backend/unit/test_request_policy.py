"""The Host/Origin matrix of the M2.01A proposal, row by row."""

import pytest

from support.asgi import HOST, ORIGIN, call, post_json

ECHO = "/api/v1/probe/echo"
LIVE = "/api/v1/system/live"
JSON = {"content-type": "application/json", "content-length": "14"}
BODY = [b'{"name": "ab"}']


@pytest.mark.tc("TC-SEC-009")
@pytest.mark.parametrize("host", ["127.0.0.1:8080", "localhost:8080", "LOCALHOST:8080"])
def test_allowed_hosts(app, host):
    assert call(app, "GET", LIVE, host=host).status == 200


@pytest.mark.tc("TC-SEC-009", "TC-SUP-M201-005")
@pytest.mark.parametrize("path", [LIVE, "/", "/assets/app.js"])
@pytest.mark.parametrize(
    "host",
    [
        "evil.example:8080",
        "localhost",
        "127.0.0.1",
        "localhost:9999",
        "localhost.:8080",
        "[::1]:8080",
        "0.0.0.0:8080",
        "192.168.1.10:8080",
        "app:8000",
        "localhost:8080@evil.example",
        "",
        None,
    ],
)
def test_other_hosts_are_rejected_everywhere(app, host, path):
    result = call(app, "GET", path, host=host)
    assert (result.status, result.code) == (400, "BAD_REQUEST")


@pytest.mark.tc("TC-SEC-009")
def test_duplicate_host_and_forwarded_host(app):
    assert call(app, "GET", LIVE, [("host", "evil.example")]).status == 400
    assert call(app, "GET", LIVE, {"x-forwarded-host": "evil.example"}).status == 200
    assert call(app, "GET", LIVE, {"x-forwarded-host": HOST}, host="evil.example").status == 400


@pytest.mark.tc("TC-SUP-M201-007")
def test_absolute_target_is_rejected(app):
    assert call(app, "GET", "http://evil.example/api/v1/system/live").status == 400


@pytest.mark.tc("TC-SEC-010")
@pytest.mark.parametrize("extra", [[], [("sec-fetch-site", "same-origin")]])
def test_same_origin_write_is_accepted(app, extra):
    result = call(app, "POST", ECHO, [("origin", ORIGIN), *JSON.items(), *extra], BODY)
    assert result.status == 200


@pytest.mark.tc("TC-SEC-010", "TC-SUP-M201-001", "TC-SUP-M201-002", "TC-SUP-M201-004")
@pytest.mark.parametrize("method", ["POST", "PATCH", "DELETE", "PUT"])
@pytest.mark.parametrize(
    "origin",
    [
        [],
        ["null"],
        ["https://evil.example"],
        ["http://localhost:3000"],
        ["http://localhost:8080"],
        ["https://127.0.0.1:8080"],
        ["http://127.0.0.1:8080/"],
        [""],
        [ORIGIN, ORIGIN],
        [ORIGIN, "https://evil.example"],
    ],
    ids=["missing", "null", "foreign", "other-port", "other-alias", "https", "slash", "empty", "twice", "mixed"],
)
def test_every_other_origin_is_rejected_before_the_body(app, method, origin):
    result = call(app, method, ECHO, [("origin", value) for value in origin] + list(JSON.items()), BODY)
    assert (result.status, result.code, result.chunks_read) == (403, "REQUEST_ORIGIN_NOT_ALLOWED", 0)
    assert result.header("connection") == "close"


@pytest.mark.tc("TC-SEC-010")
@pytest.mark.parametrize("site", ["cross-site", "same-site", "none", "unexpected"])
def test_write_with_contradicting_fetch_metadata(app, site):
    assert post_json(app, ECHO, {"name": "ab"}, sec_fetch_site=site).status == 403


@pytest.mark.tc("TC-SEC-010", "TC-SUP-M201-003")
@pytest.mark.parametrize(
    ("origin", "status"), [("https://evil.example", 403), ("null", 403), (None, 403), (ORIGIN, 415)]
)
def test_multipart_is_never_read(app, origin, status):
    headers = {"content-type": "multipart/form-data; boundary=x", "content-length": "5"}
    if origin:
        headers["origin"] = origin
    result = call(app, "POST", ECHO, headers, [b"--x--"])
    assert (result.status, result.chunks_read) == (status, 0)


@pytest.mark.tc("TC-SEC-011", "TC-SUP-M201-006")
@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({}, 200),
        ({"sec-fetch-site": "none"}, 200),
        ({"sec-fetch-site": "same-origin"}, 200),
        ({"origin": ORIGIN}, 200),
        ({"origin": "https://evil.example"}, 403),
        ({"origin": "null"}, 403),
        ({"sec-fetch-site": "cross-site"}, 403),
        ({"sec-fetch-site": "same-site"}, 403),
    ],
)
def test_api_reads(app, headers, status):
    result = call(app, "GET", LIVE, headers)
    assert result.status == status
    assert result.header("access-control-allow-origin") is None


@pytest.mark.tc("TC-SEC-011")
def test_page_can_be_opened_from_a_link_elsewhere(app):
    assert call(app, "GET", "/", {"sec-fetch-site": "cross-site", "accept": "text/html"}).status == 200


@pytest.mark.tc("TC-SEC-011")
def test_preflight_gets_no_cors_permission(app):
    result = call(app, "OPTIONS", ECHO, {"origin": "https://evil.example", "access-control-request-method": "POST"})
    assert result.status == 403
    assert not [name for name, _ in result.headers if name.startswith("access-control")]
    assert call(app, "OPTIONS", ECHO, {"origin": ORIGIN}).status == 405


@pytest.mark.tc("TC-SEC-011")
@pytest.mark.parametrize(
    "headers",
    [
        {"content-type": "text/plain"},
        {"content-type": "application/x-www-form-urlencoded"},
        {},
        {"content-type": "application/json; charset=utf-16"},
        {"content-type": "application/jsonp"},
        {"content-type": "application/json", "content-encoding": "gzip"},
    ],
)
def test_only_plain_json_bodies(app, headers):
    result = call(app, "POST", ECHO, {"origin": ORIGIN, "content-length": "14", **headers}, BODY)
    assert (result.status, result.code) == (415, "UNSUPPORTED_MEDIA_TYPE")


@pytest.mark.tc("TC-SEC-016", "TC-SUP-M201-008")
def test_body_limit_with_and_without_a_declared_length(app):
    base = {"origin": ORIGIN, "content-type": "application/json"}
    declared = call(app, "POST", ECHO, {**base, "content-length": str(1024 * 1024 + 1)}, [b"x"])
    assert (declared.status, declared.code, declared.chunks_read) == (413, "PAYLOAD_TOO_LARGE", 0)
    chunks = [b" " * 400_000] * 10
    streamed = call(app, "POST", ECHO, {**base, "transfer-encoding": "chunked"}, chunks)
    assert (streamed.status, streamed.code, streamed.chunks_read) == (413, "PAYLOAD_TOO_LARGE", 3)
    assert streamed.header("connection") == "close"
    lying = call(app, "POST", ECHO, {**base, "content-length": "10"}, chunks)
    assert lying.status == 413


@pytest.mark.tc("TC-SEC-016")
def test_body_exactly_at_the_limit_is_accepted(app):
    body = b'{"name": "ab"}' + b" " * (1024 * 1024 - 14)
    assert post_json(app, ECHO, body).status == 200


@pytest.mark.tc("TC-SEC-012", "TC-SUP-M201-009")
@pytest.mark.parametrize(
    ("method", "path", "headers", "host", "status"),
    [
        ("GET", LIVE, {}, HOST, 200),
        ("GET", "/", {"accept": "text/html"}, HOST, 200),
        ("GET", LIVE, {}, "evil", 400),
        ("POST", ECHO, {}, HOST, 403),
        ("GET", "/api/v1/nope", {}, HOST, 404),
        ("PUT", LIVE, {"origin": ORIGIN}, HOST, 405),
        ("POST", ECHO, {"origin": ORIGIN, "content-length": "3"}, HOST, 415),
        ("GET", "/api/v1/probe/crash", {}, HOST, 500),
    ],
)
def test_security_headers_on_every_response(app, method, path, headers, host, status):
    result = call(app, method, path, headers, host=host)
    assert result.status == status
    csp = result.header("content-security-policy")
    assert "default-src 'none'" in csp and "unsafe" not in csp and "http" not in csp
    assert result.header("x-content-type-options") == "nosniff"
    assert result.header("x-frame-options") == "DENY"
    assert result.header("referrer-policy") == "same-origin"
    assert result.header("cross-origin-resource-policy") == "same-origin"
    assert len(result.header("x-request-id")) == 32
    assert result.header("access-control-allow-origin") is None
    assert result.header("cache-control") == ("no-cache" if path == "/" else "no-store")
