import pytest

from app import __version__
from app.main import create_api
from support.asgi import ORIGIN, call

HTML = {"accept": "text/html,application/xhtml+xml"}


@pytest.mark.tc("TC-API-001")
def test_system_routes(app):
    live = call(app, "GET", "/api/v1/system/live")
    assert (live.status, live.json(), live.header("content-type")) == (200, {"status": "ok"}, "application/json")
    assert call(app, "GET", "/api/v1/system/version").json() == {"app": __version__, "api": "v1"}


@pytest.mark.tc("TC-ARC-009")
def test_health_without_a_database(app):
    result = call(app, "GET", "/api/v1/system/health")
    assert (result.status, result.code, result.header("retry-after")) == (503, "DATABASE_UNAVAILABLE", "5")
    assert result.json()["error"]["details"] == {"checks": {"database": "down", "schema_version": "unknown"}}


@pytest.mark.tc("TC-API-002", "TC-ARC-002")
@pytest.mark.parametrize(
    "path", ["/api", "/api/", "/api/v1", "/api/v1/nope", "/API/v1/nope", "//api/v1/nope", "/api/v2/models"]
)
def test_unknown_api_paths_are_json(app, path):
    result = call(app, "GET", path, HTML)
    assert (result.status, result.code) == (404, "ROUTE_NOT_FOUND")
    assert result.header("content-type") == "application/json"


@pytest.mark.tc("TC-API-015", "TC-ARC-003")
@pytest.mark.parametrize(
    "path",
    [
        "/api/auth/login",
        "/api/orders",
        "/api/inventory/products",
        "/api/inventory/docs",
        "/api/inventory/reservations",
        "/docs",
        "/redoc",
        "/openapi.json",
    ],
)
def test_no_legacy_or_documentation_routes(app, path):
    assert call(app, "GET", path).status == 404


@pytest.mark.tc("TC-ARC-002", "TC-SUP-M201-023")
def test_frontend_files_and_fallback(app):
    for path in ("/", "/collection", "/catalog/brands"):
        page = call(app, "GET", path, HTML)
        assert page.status == 200 and b"SYNTHETIC-SPA" in page.body
        assert page.header("cache-control") == "no-cache"
    asset = call(app, "GET", "/assets/app.js")
    assert asset.status == 200 and "javascript" in asset.header("content-type")
    assert "immutable" in asset.header("cache-control")
    assert call(app, "HEAD", "/", HTML).body == b""


@pytest.mark.tc("TC-SUP-M201-023")
@pytest.mark.parametrize(
    "path",
    [
        "/assets/missing",
        "/assets/missing.js",
        "/favicon.ico",
        "/../pyproject.toml",
        "/assets/../../x",
        "/..%2f..%2fpyproject.toml",
        "/assets/..\\index.html",
        "//etc/passwd.txt",
    ],
)
def test_missing_files_never_become_pages(app, path):
    result = call(app, "GET", path, HTML)
    assert (result.status, result.code) == (404, "ROUTE_NOT_FOUND")


def test_frontend_rejects_writes(app):
    result = call(app, "POST", "/collection", {"origin": ORIGIN})
    assert (result.status, result.header("allow")) == (405, "GET, HEAD")


def test_no_telemetry_is_configured(settings, monkeypatch):
    from importlib.metadata import distributions

    from opentelemetry import metrics, trace

    monkeypatch.setenv("FASTAPI_OTEL_AUTO_CONFIGURE", "true")
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://192.0.2.1:4318")
    api = create_api(settings)
    assert not api._native_telemetry.enabled()
    assert api._telemetry["auto_configure"] is False
    assert type(trace.get_tracer_provider()).__name__ == "ProxyTracerProvider"
    assert "Proxy" in type(metrics.get_meter_provider()).__name__
    installed = {dist.metadata["Name"].lower() for dist in distributions()}
    assert {name for name in installed if name.startswith("opentelemetry")} == {"opentelemetry-api"}
