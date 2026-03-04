"""
Ingestion pipeline: Upload → Parse → Chunk → Embed → Store.

Builds the knowledge base (chunks + vectors in Postgres) that RAG will search in Step 3.
"""

from app.ingestion.pipeline import run_ingestion_pipeline

__all__ = ["run_ingestion_pipeline"]
