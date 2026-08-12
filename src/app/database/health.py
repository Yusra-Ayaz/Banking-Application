"""Database connectivity checks used by operational endpoints."""

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from src.app.database.session import get_engine


class DatabaseHealthError(RuntimeError):
    """Raised when PostgreSQL cannot be reached safely."""


def check_database_connection() -> None:
    """Execute a minimal read-only query against PostgreSQL."""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except (RuntimeError, SQLAlchemyError) as exc:
        raise DatabaseHealthError("PostgreSQL connectivity check failed.") from exc
