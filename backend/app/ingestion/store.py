"""
Store: persist chunks and their embeddings in Postgres (pgvector).

Why: We need a durable, queryable index. Postgres + pgvector gives ACID, backups,
and vector similarity search for the retriever in Step 3.
"""

from __future__ import annotations

import json
import uuid

from pgvector.psycopg import register_vector
from psycopg import connect
from psycopg.rows import dict_row

from app.core import get_settings
from app.db.schema import ensure_ingestion_schema


def store_chunks(
    document_id: uuid.UUID,
    chunks: list[str],
    embeddings: list[list[float]],
    metadata: dict[str, str] | None = None,
) -> None:
    """Insert chunks and their embeddings into the chunks table. Schema is ensured first."""
    ensure_ingestion_schema()
    settings = get_settings()
    meta = metadata or {}
    if len(chunks) != len(embeddings):
        raise ValueError("chunks and embeddings length must match")

    with connect(settings.database_url, row_factory=dict_row) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            for i, (content, embedding) in enumerate(zip(chunks, embeddings, strict=True)):
                cur.execute(
                    """
                    INSERT INTO chunks (document_id, chunk_index, content, embedding, metadata)
                    VALUES (%s, %s, %s, %s, %s::jsonb)
                    """,
                    (document_id, i, content, embedding, json.dumps(meta)),
                )
        conn.commit()
