"""Tests for POST /v1/retrieve (response shape; full search needs DB + model)."""

import httpx
import pytest

from app.main import create_app


@pytest.mark.anyio
async def test_retrieve_returns_200_and_chunks_list() -> None:
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/v1/retrieve",
            json={"query": "What is my experience in AI?"},
        )
    assert res.status_code == 200
    data = res.json()
    assert "chunks" in data
    assert isinstance(data["chunks"], list)
    for chunk in data["chunks"]:
        assert "content" in chunk
        assert "document_id" in chunk
        assert "metadata" in chunk
        assert "score" in chunk


@pytest.mark.anyio
async def test_retrieve_accepts_top_k_and_document_ids() -> None:
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/v1/retrieve",
            json={
                "query": "test",
                "top_k": 3,
                "document_ids": ["a3abe582-0172-47b5-bf3f-bb1e7f2c0dea"],
            },
        )
    assert res.status_code == 200
    assert "chunks" in res.json()


@pytest.mark.anyio
async def test_retrieve_rejects_empty_query() -> None:
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post("/v1/retrieve", json={"query": ""})
    assert res.status_code == 422
