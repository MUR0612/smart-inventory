"""Smart Catalog files, outbound policy, and the disposable photo cache."""

import io
import json
from concurrent.futures import ThreadPoolExecutor
from email.message import Message
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image, PngImagePlugin

from app.core.errors import AppError, ErrorCode
from app.services.reference import wikimedia
from app.services.reference.cache import Cache
from app.services.reference.photos import PhotoReference
from app.services.reference.vehicles import VehicleReference
from app.services.reference.wikimedia import Unavailable, Wikimedia


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value), encoding="utf-8")


def test_catalog_uses_local_data_and_search_matches_normalized_aliases(tmp_path):
    write_json(tmp_path / "car_brands.json", [{"name": "Fictiön", "aliases": ["架空 汽車"], "country_code": None}])
    write_json(tmp_path / "tuners.json", [{"name": "Mine's", "aliases": [], "country_code": "JP"}])
    (tmp_path / "manufacturers.json").write_text("[", encoding="utf-8")
    write_json(
        tmp_path / "vehicles.json",
        [
            {
                "brand": "Fictiön",
                "model_name": "Example",
                "aliases": ["Test  GT"],
                "generation": "E1",
                "variant": None,
                "production_start": 2001,
                "production_end": None,
                "wikidata_id": None,
            },
            {"brand": "Fictiön"},
        ],
    )
    service = VehicleReference(Cache(tmp_path / "cache"), None, tmp_path)
    assert service.catalog.car_brands[0].slug == "fiction"
    assert service.catalog.tuners[0].slug == "mine-s"
    assert service.catalog.manufacturers == []
    found = service.search("架空\u3000汽車", " ＴＥＳＴ  gt ", online=True)
    assert found.online == "not_needed"
    assert [(item.model_name, item.production_start, item.source) for item in found.candidates] == [
        ("Example", 2001, "local"),
    ]
    assert service.search("Fictiön", "exa", online=False).candidates == found.candidates


def test_opt_in_search_and_cache_survive_restart(tmp_path):
    class Wiki:
        def api(self, host, **params):
            assert host == "www.wikidata.org"
            assert params["action"] == "wbsearchentities"
            assert params["search"] == "Fiction Rally GT"
            return {
                "search": [
                    {"id": "Q12", "match": {"text": "Fiction Rally GT"}},
                    {"id": "Q13", "match": {"text": "Unrelated"}},
                ]
            }

    cache = Cache(tmp_path / "cache")
    files = tmp_path / "missing"
    service = VehicleReference(cache, Wiki(), files)
    assert service.search("Fiction", "Rally GT", online=False).model_dump() == {"candidates": [], "online": "off"}
    found = service.search("Fiction", "Rally GT", online=True)
    assert found.online == "used"
    assert [(item.model_name, item.wikidata_id, item.generation) for item in found.candidates] == [
        ("Rally GT", "Q12", None),
    ]
    restarted = VehicleReference(cache, None, files)
    cached = restarted.search(" ＦＩＣＴＩＯＮ ", "rally  gt", online=True)
    assert cached.online == "not_needed" and cached.candidates == found.candidates


class Commons:
    def __init__(self):
        self.calls = []
        self.url = "https://upload.wikimedia.org/example.png"

    def api(self, host, **params):
        self.calls.append(host)
        if host == "www.wikidata.org":
            claim = {"rank": "preferred", "mainsnak": {"snaktype": "value", "datavalue": {"value": "Example.png"}}}
            return {"entities": {params["ids"]: {"claims": {"P18": [claim]}}}}
        assert host == "commons.wikimedia.org" and params["titles"] == "File:Example.png"
        info = {
            "thumburl": self.url,
            "extmetadata": {
                "Artist": {"value": "<a>Example</a> &amp; Team"},
                "LicenseShortName": {"value": "CC BY 4.0"},
            },
        }
        return {"query": {"pages": [{"title": "File:Example.png", "imageinfo": [info]}]}}

    def get(self, url, limit):
        self.calls.append(url)
        assert url == self.url and limit == 20 * 1024 * 1024
        out = io.BytesIO()
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("Comment", "discard embedded metadata")
        Image.new("RGB", (1600, 100), "red").save(out, "PNG", pnginfo=metadata)
        return out.getvalue(), "image/png"


def test_photos_keep_attribution_and_share_one_reencoded_image(tmp_path):
    commons = Commons()
    cache = Cache(tmp_path)
    service = PhotoReference(cache, commons)
    assert service.preview("Q12", online=False).model_dump() == {"photo": None, "online": "off"}
    assert commons.calls == []
    found = service.preview("Q12", online=True)
    assert found.online == "used"
    photo = found.photo
    assert (photo.author, photo.license, photo.source_url) == (
        "Example & Team",
        "CC BY 4.0",
        "https://commons.wikimedia.org/wiki/File:Example.png",
    )
    assert (photo.width, photo.height) == (1280, 80)
    assert "digest" not in found.model_dump()["photo"]
    with Image.open(io.BytesIO(service.content(photo.photo_id))) as image:
        assert image.format == "JPEG" and "comment" not in image.info
    assert service.preview("Q13", online=True).photo.photo_id == photo.photo_id
    assert len(list((tmp_path / "images").glob("*.jpg"))) == 1

    restarted = PhotoReference(cache, None)
    assert restarted.preview("Q12", online=True).online == "not_needed"
    # Independent writes, including repeated puts for the same key, must not lose another key.
    names = [f"Rally {i % 8}" for i in range(24)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda name: service.confirm("Fiction", name, "Ｇ１", photo.photo_id), names))
    restarted.unconfirm(" ＦＩＣＴＩＯＮ ", "rally  1", "g1")
    assert {item.model_name for item in restarted.confirmed().items} == set(names) - {"Rally 1"}
    with pytest.raises(AppError, match=ErrorCode.REFERENCE_NOT_FOUND):
        service.content("../example")
    next((tmp_path / "images").glob("*.jpg")).unlink()
    assert restarted.confirmed().items == []
    assert restarted.preview("Q12", online=False).photo is None


def test_network_and_cache_failures_are_optional(tmp_path):
    root = tmp_path / "not-a-directory"
    root.touch()
    cache = Cache(root)

    class Offline:
        def api(self, host, **params):
            raise Unavailable

    assert VehicleReference(cache, Offline(), tmp_path).search("Fiction", "Rally", online=True).online == "failed"
    assert PhotoReference(cache, Offline()).preview("Q12", online=True).online == "failed"
    assert PhotoReference(cache, Commons()).preview("Q12", online=True).online == "failed"
    assert PhotoReference(cache, Commons()).confirmed().items == []


@pytest.fixture
def http(monkeypatch):
    calls, responses = [], []
    clock = SimpleNamespace(now=10.0)

    def sleep(seconds):
        clock.now += seconds

    class Reply(io.BytesIO):
        def __init__(self, status, payload, headers):
            super().__init__(payload)
            self.status = status
            self.length = int(headers["Content-Length"]) if "Content-Length" in headers else None
            self.headers = Message()
            for name, value in headers.items():
                self.headers[name] = value

        def getheader(self, name, default=None):
            return self.headers.get(name, default)

    class Connection:
        def __init__(self, host, timeout):
            assert timeout == 8
            self.host = host

        def request(self, method, path, headers):
            calls.append((clock.now, self.host, method, path, headers["User-Agent"]))

        def getresponse(self):
            return Reply(*responses.pop(0))

        def close(self):
            pass

    monkeypatch.setattr(wikimedia, "time", SimpleNamespace(monotonic=lambda: clock.now, sleep=sleep))
    monkeypatch.setattr(wikimedia.http.client, "HTTPSConnection", Connection)
    return calls, responses


@pytest.mark.parametrize(
    "location",
    [
        "http://upload.wikimedia.org/file",
        "https://upload.wikimedia.org.evil.invalid/file",
        "https://upload.wikimedia.org@evil.invalid/file",
        "//evil.invalid/file",
        "https://upload.wikimedia.org:81/file",
    ],
)
def test_redirects_reject_other_origins(http, location):
    calls, responses = http
    responses.append((302, b"", {"Location": location}))
    with pytest.raises(Unavailable):
        Wikimedia().get("https://commons.wikimedia.org/image", 20)
    assert [call[1] for call in calls] == ["commons.wikimedia.org"]


def test_every_redirect_and_request_is_paced_and_size_limited(http):
    calls, responses = http
    responses.extend(
        [
            (302, b"", {"Location": "//upload.wikimedia.org/file"}),
            (200, b"ok", {"Content-Type": "image/jpeg"}),
            (200, b"oversized", {}),
            (200, b"", {"Content-Length": "5"}),
        ]
    )
    client = Wikimedia()
    assert client.get("https://commons.wikimedia.org/image", 2) == (b"ok", "image/jpeg")
    for _ in range(2):
        with pytest.raises(Unavailable):
            client.get("https://www.wikidata.org/data", 4)
    assert [(call[0], call[1]) for call in calls] == [
        (10.0, "commons.wikimedia.org"),
        (11.0, "upload.wikimedia.org"),
        (12.0, "www.wikidata.org"),
        (13.0, "www.wikidata.org"),
    ]
    assert {call[4] for call in calls} == {"DCMS-SmartCatalog/1.1 (personal local collection tool)"}
