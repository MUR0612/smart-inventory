"""Small, disposable reference files. Every cache key is a digest."""

import hashlib
import json
import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from pydantic import BaseModel, ValidationError

JSON_LIMIT = 2 * 1024 * 1024
DIGEST = r"^[0-9a-f]{64}$"


def key(*parts: str | None) -> str:
    return hashlib.sha256(json.dumps(parts).encode("ascii")).hexdigest()


def read_bytes(path: Path, limit: int) -> bytes | None:
    try:
        with path.open("rb") as file:
            data = file.read(limit + 1)
        return data if len(data) <= limit else None
    except OSError:
        return None


def read_json(path: Path, limit: int = JSON_LIMIT) -> Any:
    if data := read_bytes(path, limit):
        try:
            return json.loads(data)
        except (ValueError, RecursionError):
            pass
    return None


def record[T: BaseModel](model: type[T], data: Any) -> T | None:
    try:
        return model.model_validate(data, strict=True)
    except ValidationError:
        return None


class Cache:
    def __init__(self, root: Path):
        self.root = root

    def path(self, group: str, digest: str, suffix: str = ".json") -> Path:
        if not re.fullmatch(DIGEST, digest):
            raise ValueError("Invalid cache key")
        return self.root / group / (digest + suffix)

    @staticmethod
    def write(path: Path, data: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with NamedTemporaryFile(dir=path.parent, delete=False) as file:
                temporary = Path(file.name)
                file.write(data)
            os.replace(temporary, path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def write_json(self, path: Path, value: Any) -> None:
        self.write(path, json.dumps(value, ensure_ascii=True).encode("ascii"))
