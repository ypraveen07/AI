"""Database: connections and schema for ingestion (pgvector)."""

from app.db.schema import ensure_ingestion_schema

__all__ = ["ensure_ingestion_schema"]
