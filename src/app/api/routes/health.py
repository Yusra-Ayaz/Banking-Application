"""Operational health endpoint."""

from fastapi import APIRouter, HTTPException, status

from src.app.database.health import DatabaseHealthError, check_database_connection

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict[str, str]:
    """Return application availability without exposing configuration."""
    return {"status": "ok"}


@router.get("/health/db")
def database_health_check() -> dict[str, str]:
    """Verify that the configured PostgreSQL database accepts a simple query."""
    try:
        check_database_connection()
    except DatabaseHealthError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from exc

    return {"status": "ok", "database": "reachable"}
