"""FastAPI application entry point for PLACEZA modular monolith."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    admin,
    ai,
    auth,
    compare,
    disclosures,
    documents,
    enquiries,
    health,
    matches,
    notifications,
    properties,
    requirements,
    search,
    seller_responses,
    users,
)
from app.core.config import settings
from app.db.init_db import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize local development data; production schema is managed by Alembic."""
    if settings.app_env == "development":
        init_db(seed=True)
    elif settings.app_env == "test":
        init_db(seed=settings.seed_demo_data)
    elif settings.seed_demo_data:
        # Explicit opt-in only. Run Alembic migrations before enabling this.
        init_db(seed=True)
    yield


def create_app() -> FastAPI:
    """Create and configure the PLACEZA FastAPI application."""
    application = FastAPI(
        title=f"{settings.app_name} API",
        version="1.0.0",
        description="PLACEZA – A Multi-Agent AI System for Real Estate (Bengaluru).",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.frontend_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    for router in (
        health.router,
        auth.router,
        users.router,
        properties.router,
        search.router,
        compare.router,
        requirements.router,
        matches.router,
        notifications.router,
        seller_responses.router,
        disclosures.router,
        enquiries.router,
        documents.router,
        ai.router,
        admin.router,
    ):
        application.include_router(router, prefix="/api")

    return application


app = create_app()
