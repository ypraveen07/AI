import httpx
import pytest

from app.main import create_app


@pytest.mark.anyio
async def test_healthz_ok() -> None:
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/healthz")
    assert res.status_code == 200
    payload = res.json()
    assert payload["status"] == "ok"


@pytest.mark.anyio
async def test_readyz_shape_is_stable() -> None:
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/readyz")

    assert res.status_code in (200, 503)
    payload = res.json()
    assert "status" in payload
