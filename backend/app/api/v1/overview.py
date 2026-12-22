"""The numbers on the home page."""

from typing import Any

from fastapi import APIRouter

from . import schemas
from .common import Ready, errors
from .models import Service

router = APIRouter(prefix="/overview", tags=["overview"], dependencies=[Ready])


@router.get("", response_model=schemas.Overview, responses=errors())
def overview(service: Service) -> dict[str, Any]:
    """Distinct items and summed units, read in one consistent view."""
    return service.overview()
