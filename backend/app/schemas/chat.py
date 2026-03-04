"""Chat API request/response models (v1 contract)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    """Single message in a conversation."""

    role: Literal["user", "assistant", "system"]
    content: str = ""


class ChatRequest(BaseModel):
    """POST /v1/chat body."""

    messages: list[ChatMessage] = Field(..., min_length=1, max_length=100)
    stream: bool = False
    thread_id: str | None = None  # optional; if omitted, server generates one and returns it


class ChatResponse(BaseModel):
    """Non-streaming chat response (streaming comes later)."""

    message: ChatMessage
    request_id: str = ""
    citations: list[str] = Field(default_factory=list, max_length=50)
    thread_id: str = ""  # use this in the next request to continue the conversation
