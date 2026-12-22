import json
import logging

import pytest

from app.core.logging import JsonFormatter, configure_logging, log_event
from support.asgi import call, post_json
from support.probe import CANARY

ECHO = "/api/v1/probe/echo"


def parsed(logs):
    return [json.loads(line) for line in logs]


@pytest.mark.tc("TC-API-014", "TC-ARC-011", "TC-SEC-020", "TC-SUP-M201-010")
def test_unexpected_error_reveals_nothing(app, logs):
    result = call(app, "GET", "/api/v1/probe/crash")
    request_id = result.header("x-request-id")
    assert result.status == 500
    assert result.json() == {
        "error": {
            "code": "INTERNAL_ERROR",
            "message": "An unexpected error occurred.",
            "details": {"request_id": request_id},
        }
    }
    assert CANARY not in "".join(logs)
    assert "INSERT" not in "".join(logs)
    error, access = parsed(logs)
    assert error["event"] == "unhandled_exception"
    assert error["exc_types"][:2] == ["sqlalchemy.exc.IntegrityError", "pymysql.err.IntegrityError"]
    assert error["db_errno"] == 1062
    assert any(frame.startswith("probe.py:") for frame in error["frames"])
    assert (access["event"], access["status"], access["request_id"]) == ("request", 500, request_id)
    assert error["request_id"] == request_id


@pytest.mark.tc("TC-ARC-011", "TC-SUP-M201-011")
def test_paths_and_queries_are_logged_as_templates(app, logs):
    call(app, "GET", f"/api/v1/probe/search?q={CANARY}")
    call(app, "GET", f"/api/v1/probe/items/{CANARY}")
    call(app, "GET", f"/api/v1/{CANARY}")
    call(app, CANARY, "/api/v1/system/live")
    assert CANARY not in "".join(logs)
    assert [entry["route"] for entry in parsed(logs)][:3] == [
        "/api/v1/probe/search",
        "/api/v1/probe/items/{item}",
        "unmatched",
    ]


@pytest.mark.tc("TC-API-008", "TC-SEC-020")
def test_validation_errors_do_not_echo_input(app, logs):
    result = post_json(app, ECHO, {"name": CANARY, "count": CANARY, CANARY: 1})
    assert (result.status, result.code) == (422, "VALIDATION_ERROR")
    assert result.json()["error"]["details"]["fields"] == [
        {"loc": ["body", "name"], "type": "string_too_long", "limits": {"max_length": 5}},
        {"loc": ["body", "count"], "type": "int_parsing"},
        {"loc": ["body", "<unknown field>"], "type": "extra_forbidden"},
    ]
    assert CANARY not in result.body.decode() + "".join(logs)


@pytest.mark.tc("TC-API-008")
@pytest.mark.parametrize("body", [b"{", b'{"name": "a"', b"\xff\xfe", b"[" * 100_000])
def test_malformed_json(app, body):
    result = post_json(app, ECHO, body)
    assert (result.status, result.code) == (400, "BAD_REQUEST")


@pytest.mark.tc("TC-ARC-011")
@pytest.mark.parametrize(
    ("incoming", "kept"),
    [
        ("client-id-12345", True),
        ("short", False),
        ("x" * 65, False),
        ('a"b\\c-0123456', False),
        ("id with spaces", False),
    ],
)
def test_request_id(app, logs, incoming, kept):
    used = call(app, "GET", "/api/v1/system/live", {"x-request-id": incoming}).header("x-request-id")
    assert (used == incoming) is kept
    assert parsed(logs)[0]["request_id"] == used


@pytest.mark.tc("TC-ARC-011", "TC-SEC-020")
def test_library_records_keep_only_their_template(logs):
    logging.getLogger("some.library").warning("connected to %s", CANARY)
    logging.getLogger("some.library").error(f"Traceback:\n  {CANARY}")
    try:
        raise ValueError(CANARY)
    except ValueError:
        logging.getLogger("uvicorn.error").exception("Exception in ASGI application\n")
    assert CANARY not in "".join(logs)
    first, second, third = parsed(logs)
    assert first["template"] == "connected to %s"
    assert second["template"] == "[redacted]"
    assert third["exc_types"] == ["builtins.ValueError"]


def test_unknown_fields_are_dropped(logs):
    log_event(logging.INFO, "example", reason="x" * 500, note=CANARY, variables=["A"])
    entry = parsed(logs)[0]
    assert "note" not in entry and len(entry["reason"]) == 200 and entry["variables"] == ["A"]


@pytest.mark.tc("TC-SUP-M201-010")
def test_uncaught_exceptions_use_the_same_format(capsys, monkeypatch):
    import sys
    import threading

    root = logging.getLogger()
    monkeypatch.setattr(root, "handlers", [])
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    level = root.level
    try:
        configure_logging("INFO")
        assert isinstance(root.handlers[0].formatter, JsonFormatter)
        sys.excepthook(ValueError, ValueError(CANARY), None)
        thread = threading.Thread(target=lambda: int(CANARY))
        thread.start()
        thread.join()
    finally:
        root.setLevel(level)
        logging.captureWarnings(False)
    output = capsys.readouterr()
    assert CANARY not in output.out + output.err
    assert output.out.count("uncaught_exception") == 2
