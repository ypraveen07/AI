"""
Ingest API tests: POST /v1/ingest contract (pipeline can be mocked to avoid model load).
"""

import io

import httpx
import pytest

from app.main import create_app


@pytest.mark.anyio
async def test_ingest_requires_file() -> None:
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # No file field
        res = await client.post("/v1/ingest")
    assert res.status_code in (422, 400)


@pytest.mark.anyio
@pytest.mark.skip(
    reason="Full pipeline needs DB + sentence-transformers; run manually with infra up"
)
async def test_ingest_full_pipeline_e2e() -> None:
    """Full pipeline: needs Postgres + pgvector + sentence-transformers. Run manually when deps ready."""
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    files = {"file": ("doc.txt", io.BytesIO(b"Hello world."), "text/plain")}
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post("/v1/ingest", files=files)
    assert res.status_code == 200
    data = res.json()
    assert "document_id" in data
    assert "chunks_stored" in data
    assert data["filename"] == "doc.txt"
