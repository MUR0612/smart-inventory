"""All version 1 routes."""

from fastapi import APIRouter

from . import catalog, covers, exchange, models, overview, reference, system

router = APIRouter(prefix="/api/v1")
router.include_router(system.router)
router.include_router(models.router)
router.include_router(covers.router)
router.include_router(overview.router)
router.include_router(models.tuners)
router.include_router(catalog.router)
router.include_router(exchange.router)
router.include_router(reference.router)
