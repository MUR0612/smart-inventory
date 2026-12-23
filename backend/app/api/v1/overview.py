"""The numbers on the home page."""

from typing import Annotated, Any

from fastapi import APIRouter, Query

from . import schemas
from .common import Ready, errors
from .models import Service

router = APIRouter(prefix="/overview", tags=["overview"], dependencies=[Ready])


@router.get("", response_model=schemas.Overview, response_model_exclude_unset=True, responses=errors())
def overview(
    service: Service,
    include_distributions: Annotated[bool, Query(description="Also send owned_distribution.")] = False,
) -> dict[str, Any]:
    """Distinct items and summed units, read in one consistent view."""
    return service.overview(include_distributions)
