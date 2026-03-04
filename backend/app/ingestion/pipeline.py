"""
Orchestrate ingestion: parse → chunk → embed → store.

Single entry point: run_ingestion_pipeline(content, filename) returns document_id and chunk count.
"""

from __future__ import annotations

import uuid

from app.core import get_settings
from app.ingestion.chunker import chunk_text
from app.ingestion.embedder import embed_texts
from app.ingestion.parsers import parse_file
from app.ingestion.store import store_chunks


def run_ingestion_pipeline(
    content: bytes,
    filename: str,
) -> tuple[uuid.UUID, int]:
    """
    Run full pipeline: parse → chunk → embed → store.
    Returns (document_id, number_of_chunks_stored). Raises on parse or store errors.
    """
    settings = get_settings()
    document_id = uuid.uuid4()

    text = parse_file(content, filename)
    print(f"text: {text}")
    print(f"settings.ingest_chunk_size: {settings.ingest_chunk_size}")
    print(f"settings.ingest_chunk_overlap: {settings.ingest_chunk_overlap}")
    chunks = chunk_text(
        text,
        chunk_size=settings.ingest_chunk_size,
        overlap=settings.ingest_chunk_overlap,
    )
    if not chunks:
        return document_id, 0

    embeddings = embed_texts(settings.ingest_embed_model, chunks)
    store_chunks(
        document_id,
        chunks,
        embeddings,
        metadata={"filename": filename},
    )
    return document_id, len(chunks)
