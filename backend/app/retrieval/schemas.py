"""Response shape for a single retrieved chunk (content + citations)."""

from __future__ import annotations

from pydantic import BaseModel


class RetrievedChunk(BaseModel):
    """One chunk returned by retrieval, with source info for citations."""

    content: str
    document_id: str
    metadata: dict[str, str] = {}
    score: float = 0.0  # higher = more similar (derived from pgvector distance)
