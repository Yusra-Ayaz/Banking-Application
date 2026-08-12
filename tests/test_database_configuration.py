import pytest

from src.app.core.config import get_settings
from src.app.database.session import get_database_url, get_engine


def test_postgresql_database_url_configures_sqlalchemy_without_connecting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://wallet_user@localhost:5432/wallet_db"
    )
    get_settings.cache_clear()
    get_engine.cache_clear()

    engine = get_engine()

    assert engine.url.drivername == "postgresql+psycopg"
    assert engine.url.database == "wallet_db"
    engine.dispose()


def test_non_postgresql_database_url_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite:///not-supported.db")
    get_settings.cache_clear()
    get_engine.cache_clear()

    with pytest.raises(ValueError, match="PostgreSQL"):
        get_database_url()
