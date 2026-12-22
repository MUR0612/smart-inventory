"""Synthetic import files and the steps of an import."""

import csv
import io
import json
from typing import Any

import openpyxl

from support.client import Client

BASE = ("car_brand", "model_manufacturer", "model_name")


def csv_file(*rows: dict[str, Any], header: tuple[str, ...] | None = None) -> bytes:
    names = header or tuple(dict.fromkeys([*BASE, *(name for row in rows for name in row)]))
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(names)
    writer.writerows([["" if row.get(name) is None else row[name] for name in names] for row in rows])
    return out.getvalue().encode("utf-8")


def xlsx_file(sheets: dict[str, list[list[Any]]]) -> bytes:
    book = openpyxl.Workbook()
    book.remove(book.active)
    for title, rows in sheets.items():
        sheet = book.create_sheet(title)
        for row in rows:
            sheet.append(row)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def item_row(name: str, **more: Any) -> dict[str, Any]:
    return {"car_brand": "Toyota", "model_manufacturer": "Tomica", "model_name": name, **more}


class Import:
    """One session. ``preview`` remembers the token for ``commit``."""

    def __init__(self, client: Client, data: bytes, filename: str = "synthetic.csv"):
        result = client.upload(filename, data)
        assert result.status == 201, result.body
        self.client = client
        self.path = f"/imports/sessions/{result.json()['session_id']}"
        self.session = result.json()
        self.token = None
        self.found = None
        self.chosen: dict[str, Any] = {}

    def preview(self, **options: Any):
        self.chosen = options
        result = self.client.send("POST", f"{self.path}/preview", options)
        if result.status == 200:
            self.found = result.json()
            self.token = self.found["token"]
        return result

    def look(self, **options: Any) -> dict[str, Any]:
        result = self.preview(**options)
        assert result.status == 200, result.body
        return self.found

    def creating(self, **options: Any) -> dict[str, Any]:
        """A preview that creates every missing name and confirms every suggested one."""
        found = self.look(**options)
        extra = {}
        for kind in ("brands", "manufacturers", "tags"):
            more = {"origin_country_code": None} if kind == "brands" else {}
            chosen = list(options.get(kind, []))
            for entry in found["classifications"][kind]:
                if entry["status"] == "unresolved":
                    chosen.append({"name": entry["name"], "create": True, **more})
                elif entry["status"] == "suggested":  # the user says: yes, that one
                    chosen.append({"name": entry["name"], "id": entry["id"]})
            extra[kind] = chosen
        return self.look(**{**options, **extra})

    def ready(self) -> list[int]:
        return [row["row"] for row in self.found["rows"] if row["status"] in ("new", "update", "unchanged")]

    def commit(self, rows: list[int] | None = None, token: str | None = None):
        body = {"token": token or self.token, "rows": self.ready() if rows is None else rows}
        return self.client.send("POST", f"{self.path}/commit", body)

    def done(self, rows: list[int] | None = None) -> dict[str, Any]:
        result = self.commit(rows)
        assert result.status == 200, result.body
        return result.json()


def statuses(found: dict[str, Any]) -> list[str]:
    return [row["status"] for row in found["rows"]]


def exported(client: Client, **query: Any) -> list[dict[str, Any]]:
    """The JSON export, ordered by content so that two databases compare."""
    document = json.loads(client.download("/exports", format="json", **query))
    for item in document["items"]:
        item["tags"] = sorted(item["tags"])
    return sorted(document["items"], key=lambda item: json.dumps(item, sort_keys=True, ensure_ascii=False))


def everything(client: Client) -> Any:
    """All stored data, to prove that something changed nothing."""
    listed = [client.get(path) for path in ("/car-brands", "/manufacturers", "/tags")]
    return [client.get("/models", page_size="100", sort="created_at"), *listed]
