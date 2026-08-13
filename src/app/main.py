"""Application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.app.api.routes.accounts import router as accounts_router
from src.app.api.routes.auth import router as auth_router
from src.app.api.routes.health import router as health_router
from src.app.api.routes.notifications import router as notifications_router
from src.app.api.routes.transactions import router as transactions_router
from src.app.api.routes.users import router as users_router
from src.app.core.config import get_settings
from src.app.database.migrations import apply_auth_migration, apply_notifications_migration
from src.app.database.session import Base, get_engine
import src.app.models  # noqa: F401 - register all mapped tables before schema creation
from src.app.services.development_seed import ensure_demo_wallet


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manage application lifecycle without connecting to PostgreSQL on startup."""
    Base.metadata.create_all(bind=app.state.database_engine)
    apply_auth_migration()
    apply_notifications_migration()
    if get_settings().app_env.lower() not in {"production", "prod"}:
        ensure_demo_wallet()
    app.state.lifecycle_status = "started"
    yield
    app.state.lifecycle_status = "stopped"


def create_application() -> FastAPI:
    """Create the API application and register routes."""
    settings = get_settings()
    settings.require_production_secrets()
    app = FastAPI(title=settings.app_name, debug=settings.debug, lifespan=lifespan)
    app.state.database_engine = get_engine()
    if settings.allowed_cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.allowed_cors_origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type"],
        )
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(users_router)
    app.include_router(accounts_router)
    app.include_router(transactions_router)
    app.include_router(notifications_router)
    return app


app = create_application()
