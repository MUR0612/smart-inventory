"""All version 1 routes."""

from fastapi import APIRouter

from . import catalog, models, system

router = APIRouter(prefix="/api/v1")
router.include_router(system.router)
router.include_router(models.router)
router.include_router(catalog.router)
