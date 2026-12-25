"""Pieces shared by the item and catalog routes."""

from typing import Annotated, Any, Literal

from fastapi import Depends, Query, Request

from app.services.system import SystemService

from .schemas import ErrorEnvelope

Confirmed = Annotated[Literal["true"], Query(description="Set by the client after the user confirmed the deletion.")]


def errors(*, database: bool = True, **codes: str) -> dict[int | str, dict[str, Any]]:
    """OpenAPI entries such as ``errors(e404="MODEL_NOT_FOUND")``, plus those every route shares."""
    common = {
        "e400": "BAD_REQUEST",
        "e403": "REQUEST_ORIGIN_NOT_ALLOWED",
        "e422": "VALIDATION_ERROR",
        "e500": "INTERNAL_ERROR",
    }
    if database:
        common["e503"] = "DATABASE_UNAVAILABLE"
    return {
        int(status[1:]): {"model": ErrorEnvelope, "description": description}
        for status, description in sorted({**common, **codes}.items())
    }


def _ready(request: Request) -> None:
    system: SystemService = request.app.state.system
    system.require_ready()


Ready = Depends(_ready)
