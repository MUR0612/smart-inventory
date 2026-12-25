"""Composition root: the only module that connects all layers."""

import logging
from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from starlette.types import ASGIApp

from app import __version__
from app.api.error_handlers import install_error_handlers
from app.api.middleware.body_policy import BodyPolicy
from app.api.middleware.boundary import RequestBoundary
from app.api.middleware.request_policy import RequestPolicy
from app.api.v1.router import router as v1_router
from app.core.config import Settings
from app.core.logging import log_event
from app.db.engine import build_engine
from app.db.schema_version import EXPECTED_SCHEMA_VERSION
from app.db.uow import Database
from app.services.catalog import CatalogService
from app.services.collection import CollectionService
from app.services.covers import CoverService
from app.services.exchange.exporter import ExportService
from app.services.exchange.importer import ImportService
from app.services.mutations import MutationService
from app.services.reference.cache import Cache
from app.services.reference.photos import PhotoReference
from app.services.reference.vehicles import VehicleReference
from app.services.reference.wikimedia import Wikimedia
from app.services.system import SystemService
from app.web.spa import StaticFrontend


def create_api(settings: Settings, extra_routers: Iterable[APIRouter] = ()) -> FastAPI:
    database = Database(build_engine(settings.database))

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        log_event(
            logging.INFO,
            "started",
            version=__version__,
            environment=settings.environment,
            schema_expected=EXPECTED_SCHEMA_VERSION,
        )
        yield
        database.dispose()
        log_event(logging.INFO, "stopped")

    api = FastAPI(
        title="DCMS API",
        version=__version__,
        lifespan=lifespan,
        # Swagger UI and ReDoc load scripts from a CDN.
        openapi_url=None,
        docs_url=None,
        redoc_url=None,
        redirect_slashes=False,
        generate_unique_id_function=lambda route: route.name,
        # FastAPI ships OpenTelemetry hooks. DCMS sends no telemetry anywhere.
        telemetry={
            "tracing": False,
            "metrics": False,
            "logs": False,
            "operation_spans": False,
            "auto_configure": False,
        },
    )
    api.state.database = database
    api.state.catalog = CatalogService(database)
    api.state.collection = CollectionService(database)
    api.state.covers = CoverService(database)
    api.state.mutations = MutationService(database)
    api.state.imports = ImportService(database)
    api.state.exports = ExportService(database)
    api.state.system = SystemService(database, EXPECTED_SCHEMA_VERSION)
    reference_cache = Cache(settings.reference_dir)
    wikimedia = Wikimedia()
    api.state.reference_vehicles = VehicleReference(reference_cache, wikimedia)
    api.state.reference_photos = PhotoReference(reference_cache, wikimedia)
    install_error_handlers(api)
    api.include_router(v1_router)
    for router in extra_routers:
        api.include_router(router)
    return api


def wrap(api: FastAPI, settings: Settings) -> ASGIApp:
    """Add the request layers, listed from the innermost to the outermost."""
    app: ASGIApp = StaticFrontend(api, settings.static_dir)
    app = BodyPolicy(app)
    app = RequestPolicy(app, settings.allowed_hosts)
    return RequestBoundary(app)


def create_app(settings: Settings) -> ASGIApp:
    return wrap(create_api(settings), settings)
