import pytest

from src.app.core.config import get_settings
from src.app.database.session import get_engine


@pytest.fixture(autouse=True)
def clear_configuration_caches() -> None:
    """Keep environment-based configuration isolated between tests."""
    get_settings.cache_clear()
    get_engine.cache_clear()
    yield
    get_settings.cache_clear()
    get_engine.cache_clear()
