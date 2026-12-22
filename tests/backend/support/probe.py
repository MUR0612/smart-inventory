"""Routes that exist only in tests, to exercise the request layers."""

from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import IntegrityError

CANARY = "CANARY-7f3a-private-note"

router = APIRouter(prefix="/api/v1/probe")


class Probe(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Annotated[str, Field(max_length=5)]
    count: int = 0


@router.post("/echo")
def echo(probe: Probe) -> Probe:
    return probe


@router.get("/search")
def search(q: str) -> dict[str, int]:
    return {"length": len(q)}


@router.get("/items/{item}")
def item(item: str) -> dict[str, int]:
    return {"length": len(item)}


@router.get("/crash")
def crash() -> None:
    import pymysql

    try:
        raise pymysql.err.IntegrityError(1062, f"Duplicate entry '{CANARY}' for key 'uq'")
    except pymysql.err.IntegrityError as error:
        raise IntegrityError(f"INSERT '{CANARY}'", {"note": CANARY}, error) from error
