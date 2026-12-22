"""Shared fixtures, and per-case evidence for the traceability matrix.

``@pytest.mark.tc("TC-SEC-009")`` links a test to planned cases. When
DCMS_EVIDENCE_DIR is set, results are written there grouped by case ID.
"""

import json
import logging
import os
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

import pytest

from app.core.config import load_settings
from app.core.logging import JsonFormatter
from app.main import create_api, wrap
from support.probe import router as probe_router

_results: dict[str, dict[str, str]] = defaultdict(dict)
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
UNIT_ENV = {
    "DCMS_PUBLIC_PORT": "8080",
    "DCMS_DB_HOST": "127.0.0.1",
    "DCMS_DB_PORT": "1",
    "DCMS_DB_NAME": "dcms",
    "DCMS_DB_APP_USER": "dcms_app",
    "DCMS_DB_APP_PASSWORD": "unit-test-only-0123456789-abcdefghij",
}


def pytest_configure(config):
    config.addinivalue_line("markers", "tc(*ids): planned test cases this test provides evidence for")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    report = (yield).get_result()
    if report.when == "call" or report.outcome != "passed":
        for marker in item.iter_markers("tc"):
            for case in marker.args:
                _results[case][item.nodeid] = report.outcome


def pytest_sessionfinish():
    if directory := os.environ.get("DCMS_EVIDENCE_DIR"):
        part = os.environ.get("DCMS_TEST_PART", "all")
        Path(directory, f"cases-pytest-{part}.json").write_text(json.dumps(_results, indent=1, sort_keys=True))


@pytest.fixture(scope="session")
def settings():
    return replace(load_settings(UNIT_ENV), static_dir=FIXTURES / "synthetic_spa")


@pytest.fixture(scope="session")
def app(settings):
    """The complete request stack plus probe routes; no database is reachable."""
    return wrap(create_api(settings, extra_routers=[probe_router]), settings)


@pytest.fixture
def logs():
    """Everything the production formatter writes, one parsed object per line."""
    lines: list[str] = []

    class Capture(logging.Handler):
        def emit(self, record):
            lines.append(self.format(record))

    handler = Capture()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    previous = root.level
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    yield lines
    root.removeHandler(handler)
    root.setLevel(previous)
