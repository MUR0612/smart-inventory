"""Liveness, readiness and version."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from starlette.responses import JSONResponse

from app import __version__
from app.api.responses import error_response
from app.core.errors import DatabaseUnavailable
from app.services.system import SystemService

router = APIRouter(prefix="/system", tags=["system"])


class Live(BaseModel):
    status: Literal["ok"] = "ok"


class Checks(BaseModel):
    database: str
    schema_version: str


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    checks: Checks


class Version(BaseModel):
    app: str = __version__
    api: Literal["v1"] = "v1"


def system_service(request: Request) -> SystemService:
    return request.app.state.system


@router.get("/live")
def live() -> Live:
    """The process answers. Never touches the database, so an outage causes no restart."""
    return Live()


@router.get("/health", response_model=Health)
def health(system: Annotated[SystemService, Depends(system_service)]) -> Health | JSONResponse:
    """Ready to serve: database reachable and at the expected schema version."""
    state = system.readiness()
    checks = Checks(database=state.database, schema_version=state.schema)
    if not state.ready:
        # "outcome" describes writes, so it has no place in a health report.
        error = DatabaseUnavailable()
        error.details = {"checks": checks.model_dump()}
        return error_response(error)
    return Health(checks=checks)


@router.get("/version")
def version() -> Version:
    return Version()
