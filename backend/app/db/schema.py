"""
Ingestion schema: pgvector extension + chunks table.

Why: We need a persistent index of (chunk text, embedding vector, metadata)
so the retriever (Step 3) can run similarity search. One DB for metadata + vectors.
"""

from __future__ import annotations

from pgvector.psycopg import register_vector
from psycopg import connect
from psycopg.rows import dict_row

from app.core import get_settings


def ensure_ingestion_schema() -> None:
    """Create pgvector extension and chunks table if they do not exist."""
    settings = get_settings()
    with connect(settings.database_url, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.commit()
        # Register vector adapter after extension exists so psycopg knows the type
        register_vector(conn)
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS chunks (
                    id BIGSERIAL PRIMARY KEY,
                    document_id UUID NOT NULL,
                    chunk_index INT NOT NULL,
                    content TEXT NOT NULL,
                    embedding vector(384),
                    metadata JSONB DEFAULT '{}',
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks(document_id)")
            # Vector index (ivfflat/hnsw) is better created after we have rows; for now we use sequential scan.
        conn.commit()
