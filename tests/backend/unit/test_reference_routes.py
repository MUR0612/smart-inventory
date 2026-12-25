"""Exercise the reference router with the normal ASGI request policy."""

import json
from dataclasses import replace

from app.main import create_api, wrap
from app.services.reference.vehicles import SearchResult
from support.asgi import call, post_json

REFERENCE = "/api/v1/reference"


def test_reference_routes_are_available_without_the_database(settings, tmp_path, logs, monkeypatch):
    settings = replace(settings, reference_dir=tmp_path / "not-created")
    api = create_api(settings)
    app = wrap(api, settings)
    catalog = call(app, "GET", f"{REFERENCE}/catalog")
    assert catalog.status == 200
    assert set(catalog.json()) == {"car_brands", "manufacturers", "tuners"}
    assert call(app, "GET", f"{REFERENCE}/photos").json() == {"items": []}
    absent = call(app, "GET", f"{REFERENCE}/photos/{'0' * 64}")
    assert (absent.status, absent.code) == (404, "REFERENCE_NOT_FOUND")
    body = {"brand": "Synthetic Brand", "query": "Synthetic Private Query"}
    result = post_json(app, f"{REFERENCE}/vehicles/search", body)
    assert result.json() == {"candidates": [], "online": "off"}
    assert post_json(app, f"{REFERENCE}/vehicles/search", body, origin="http://example.invalid").status == 403
    external_url = {"wikidata_id": "Q1", "url": "https://example.invalid"}
    assert post_json(app, f"{REFERENCE}/photos/preview", external_url).status == 422
    assert "Synthetic Private Query" not in json.dumps(logs)

    searches = []

    def search(brand, query, online):
        searches.append((brand, query, online))
        return SearchResult(candidates=[], online="failed")

    monkeypatch.setattr(api.state.reference_vehicles, "search", search)
    rows = [
        {"row": 2, "brand": "Fiction", "model_name": "Rally GT"},
        {"row": 3, "brand": "ＦＩＣＴＩＯＮ", "model_name": "rally  gt", "generation": "R2"},
    ]
    result = post_json(app, f"{REFERENCE}/complete", {"rows": rows, "online": True})
    assert result.json() == {"rows": [{"row": 2, "candidates": []}, {"row": 3, "candidates": []}], "online": "failed"}
    assert searches == [("Fiction", "Rally GT", True)]
    assert post_json(app, f"{REFERENCE}/complete", {"rows": [rows[0]] * 201}).status == 422
