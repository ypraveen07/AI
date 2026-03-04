"""Retrieve API: semantic search over the knowledge base with citations (Step 3)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.retrieval import retrieve
from app.retrieval.schemas import RetrievedChunk

router = APIRouter()


class RetrieveRequest(BaseModel):
    """POST /v1/retrieve body."""

    query: str = Field(..., min_length=1, max_length=2000)
    top_k: int | None = Field(None, ge=1, le=50)
    document_ids: list[str] | None = None


class RetrieveResponse(BaseModel):
    """List of chunks with citations."""

    chunks: list[RetrievedChunk]


@router.post("", response_model=RetrieveResponse)
def retrieve_post(body: RetrieveRequest) -> RetrieveResponse:
    """
    Run semantic search: embed query, return top-k chunks with document_id and metadata (citations).
    Optionally restrict to specific document_ids.
    """
    doc_ids: list[UUID] | None = None
    if body.document_ids:
        try:
            doc_ids = [UUID(d) for d in body.document_ids]
        except ValueError as e:
            raise HTTPException(status_code=400, detail=f"Invalid document_id: {e}") from e
    chunks = retrieve(query=body.query, top_k=body.top_k, document_ids=doc_ids)
    return RetrieveResponse(chunks=chunks)
