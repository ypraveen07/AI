"""Tests for /v1/chat and request ID behavior."""

from unittest.mock import patch

import httpx
import pytest

from app.core.request_id import REQUEST_ID_HEADER
from app.main import create_app


@patch("app.api.routes.v1.chat.run_rag_graph", return_value=("Test RAG answer.", ["doc.pdf"], "thread-abc"))
@pytest.mark.anyio
async def test_chat_returns_200_and_contract(_mock_rag: object) -> None:
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/v1/chat",
            json={
                "messages": [{"role": "user", "content": "Hello"}],
                "stream": False,
            },
        )
    assert res.status_code == 200
    payload = res.json()
    assert "message" in payload
    assert payload["message"]["role"] == "assistant"
    assert "content" in payload["message"]
    assert "request_id" in payload
    assert payload["request_id"] != ""
    assert "citations" in payload
    assert payload["citations"] == ["doc.pdf"]
    assert payload["message"]["content"] == "Test RAG answer."
    assert payload["thread_id"] == "thread-abc"
    assert REQUEST_ID_HEADER in res.headers
    assert res.headers[REQUEST_ID_HEADER] == payload["request_id"]


@pytest.mark.anyio
async def test_chat_rejects_empty_user_message() -> None:
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/v1/chat",
            json={"messages": [{"role": "user", "content": "   "}], "stream": False},
        )
    assert res.status_code == 400


@patch("app.api.routes.v1.chat.run_rag_graph", return_value=("Hi back.", [], "thread-xyz"))
@pytest.mark.anyio
async def test_chat_echoes_request_id_from_client(_mock_rag: object) -> None:
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    custom_id = "my-correlation-id-123"
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/v1/chat",
            json={"messages": [{"role": "user", "content": "Hi"}], "stream": False},
            headers={REQUEST_ID_HEADER: custom_id},
        )
    assert res.status_code == 200
    assert res.headers[REQUEST_ID_HEADER] == custom_id
    assert res.json()["request_id"] == custom_id


@patch("app.api.routes.v1.chat.run_rag_graph", return_value=("Streamed answer.", ["doc.pdf"], "thread-stream"))
@pytest.mark.anyio
async def test_chat_streams_when_requested(_mock_rag: object) -> None:
    app = create_app()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/v1/chat",
            json={"messages": [{"role": "user", "content": "Hi"}], "stream": True},
        )
        body = await res.aread()
    assert res.status_code == 200
    assert res.headers.get("content-type", "").startswith("text/plain")
    assert b"Streamed answer." in body
    # Thread ID is returned via header in streaming mode
    assert res.headers.get("X-Thread-ID") == "thread-stream"
