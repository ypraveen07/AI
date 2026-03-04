"""
Ingest API: upload documents into the knowledge base (Step 2 pipeline).

POST /v1/ingest: accept a file → parse → chunk → embed → store; return document_id and chunk count.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.ingestion.pipeline import run_ingestion_pipeline

router = APIRouter()


@router.post("")
async def ingest_post(file: Annotated[UploadFile, File()]) -> dict:
    """
    Upload a document (.txt, .md, or .pdf). It is parsed, chunked, embedded, and stored.
    Returns document_id (for later retrieval/filtering) and chunks_stored.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty file")
    try:
        document_id, chunks_stored = run_ingestion_pipeline(content, file.filename)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {
        "document_id": str(document_id),
        "chunks_stored": chunks_stored,
        "filename": file.filename,
    }
