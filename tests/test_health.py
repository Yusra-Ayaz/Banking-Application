import httpx
import pytest

from src.app.main import app


@pytest.mark.anyio
async def test_health_check() -> None:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.anyio
async def test_application_starts() -> None:
    async with app.router.lifespan_context(app):
        assert app.state.lifecycle_status == "started"


@pytest.mark.anyio
async def test_database_health_check_uses_connectivity_service(monkeypatch) -> None:
    monkeypatch.setattr(
        "src.app.api.routes.health.check_database_connection", lambda: None
    )

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health/db")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "reachable"}
