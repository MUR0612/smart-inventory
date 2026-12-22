"""A small API client over the in-process application, plus synthetic data."""

import itertools
import json
from typing import Any
from urllib.parse import urlencode

from support.asgi import ORIGIN, Result, call

_numbers = itertools.count(1)


class Client:
    def __init__(self, app):
        self.app = app
        self.timeout = 20.0

    def send(self, method: str, path: str, payload: Any = None, **query: Any) -> Result:
        target = f"/api/v1{path}" + (f"?{urlencode(query)}" if query else "")
        headers = {"origin": ORIGIN}
        chunks = None
        if payload is not None:
            body = json.dumps(payload).encode()
            headers |= {"content-type": "application/json", "content-length": str(len(body))}
            chunks = [body]
        return call(self.app, method, target, headers, chunks, timeout=self.timeout)

    def merge(self, source_id: str, body: dict[str, Any]) -> Result:
        """Preview the chosen values, then commit them. A refused preview leaves a confirmation that fits nothing."""
        chosen = {name: body[name] for name in ("target_id", "collection", "tag_ids") if name in body}
        return self._confirmed(f"/models/{source_id}/merge", chosen, body)

    def customize(self, source_id: str, body: dict[str, Any]) -> Result:
        chosen = {name: body[name] for name in ("quantity", "target_id", "new_target") if name in body}
        return self._confirmed(f"/models/{source_id}/customize", chosen, body)

    def _confirmed(self, path: str, chosen: dict[str, Any], body: dict[str, Any]) -> Result:
        preview = self.send("POST", f"{path}/preview", chosen)
        found = preview.json().get("confirmation") if preview.status == 200 else None
        return self.send("POST", path, {"confirmation": found or "0" * 64, **body})

    def get_pairs(self, path: str, pairs: list[tuple[str, Any]]) -> Any:
        """A GET whose query may repeat a name."""
        result = self.send("GET", f"{path}?{urlencode(pairs)}")
        assert result.status == 200, result.body
        return result.json()

    def get(self, path: str, **query: Any) -> Any:
        result = self.send("GET", path, **query)
        assert result.status == 200, result.body
        return result.json()

    def add(self, path: str, **values: Any) -> Any:
        result = self.send("POST", path, values)
        assert result.status == 201, result.body
        return result.json()

    def count(self) -> int:
        return self.get("/models")["pagination"]["total_items"]

    # --- synthetic data

    def brand(self, **values: Any) -> int:
        return self.add("/car-brands", **{"name": f"Brand {next(_numbers)}", **values})["id"]

    def maker(self, **values: Any) -> int:
        return self.add("/manufacturers", **{"name": f"Maker {next(_numbers)}", **values})["id"]

    def tag(self, **values: Any) -> int:
        return self.add("/tags", **{"name": f"Tag {next(_numbers)}", **values})["id"]

    def item(self, **values: Any) -> Any:
        """A new item. Brand and maker are created unless they are given."""
        values.setdefault("model_name", f"Model {next(_numbers)}")
        if "car_brand_id" not in values:
            values["car_brand_id"] = self.brand()
        if "model_manufacturer_id" not in values:
            values["model_manufacturer_id"] = self.maker()
        return self.add("/models", **values)

    def edit(self, item: Any, **changes: Any) -> Result:
        return self.send("PATCH", f"/models/{item['id']}", {"expected_revision": item["revision"], **changes})

    # --- files

    def upload(self, filename: str, data: bytes, field: str = "file") -> Result:
        body, content_type = multipart(filename, data, field)
        headers = {"origin": ORIGIN, "content-type": content_type, "content-length": str(len(body))}
        return call(self.app, "POST", "/api/v1/imports/sessions", headers, [body], timeout=self.timeout)

    def download(self, path: str, **query: Any) -> bytes:
        result = self.send("GET", path, **query)
        assert result.status == 200, result.body
        return result.body


def multipart(filename: str, data: bytes, field: str = "file") -> tuple[bytes, str]:
    boundary = "dcms-test-boundary-7f3a"
    head = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
        "Content-Type: application/octet-stream\r\n\r\n"
    )
    body = head.encode("utf-8") + data + f"\r\n--{boundary}--\r\n".encode()
    return body, f"multipart/form-data; boundary={boundary}"
