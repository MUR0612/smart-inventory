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

    def send(self, method: str, path: str, payload: Any = None, **query: Any) -> Result:
        target = f"/api/v1{path}" + (f"?{urlencode(query)}" if query else "")
        headers = {"origin": ORIGIN}
        chunks = None
        if payload is not None:
            body = json.dumps(payload).encode()
            headers |= {"content-type": "application/json", "content-length": str(len(body))}
            chunks = [body]
        return call(self.app, method, target, headers, chunks)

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
