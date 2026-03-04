"""
Semantic search: embed query, find nearest chunks in pgvector, optionally rerank, return with citations.
"""

from __future__ import annotations

import uuid

from pgvector import Vector
from pgvector.psycopg import register_vector
from psycopg import connect
from psycopg.rows import dict_row

from app.core import get_settings
from app.db.schema import ensure_ingestion_schema
from app.ingestion.embedder import embed_texts
from app.retrieval.reranker import rerank as rerank_scores
from app.retrieval.schemas import RetrievedChunk


def _rows_to_chunks(
    rows: list[dict], *, use_scores: list[float] | None = None
) -> list[RetrievedChunk]:
    """Build RetrievedChunk list from DB rows; if use_scores is provided, use those (after rerank)."""
    out: list[RetrievedChunk] = []
    for i, row in enumerate(rows):
        if use_scores is not None and i < len(use_scores):
            score = float(use_scores[i])
            # Normalize to [0,1] for display if needed; cross-encoder scores can be unbounded
            score = round(max(0.0, min(1.0, score)), 4)
        else:
            dist = float(row["distance"])
            score = round(max(0.0, min(1.0, 1.0 - dist)), 4)
        meta = row["metadata"] or {}
        if not isinstance(meta, dict):
            meta = {}
        meta = {str(a): str(b) for a, b in meta.items()}
        out.append(
            RetrievedChunk(
                content=row["content"],
                document_id=str(row["document_id"]),
                metadata=meta,
                score=score,
            )
        )
    return out


def retrieve(
    query: str,
    top_k: int | None = None,
    document_ids: list[uuid.UUID] | None = None,
) -> list[RetrievedChunk]:
    """
    Embed the query, run vector similarity search, optionally rerank with a cross-encoder,
    return top-k chunks with citations.
    """
    settings = get_settings()
    k = top_k if top_k is not None else settings.retrieval_top_k
    k = max(1, min(k, 50))

    if not query or not query.strip():
        return []

    use_rerank = settings.retrieval_rerank_enabled
    limit = min(settings.retrieval_rerank_candidates, 100) if use_rerank else k

    ensure_ingestion_schema()
    query_embedding = embed_texts(settings.ingest_embed_model, [query.strip()])
    if not query_embedding:
        return []
    qvec = Vector(query_embedding[0])

    with connect(settings.database_url, row_factory=dict_row) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            if document_ids:
                cur.execute(
                    """
                    SELECT content, document_id, metadata, embedding <=> %s::vector AS distance
                    FROM chunks
                    WHERE document_id = ANY(%s)
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s
                    """,
                    (qvec, document_ids, qvec, limit),
                )
            else:
                cur.execute(
                    """
                    SELECT content, document_id, metadata, embedding <=> %s::vector AS distance
                    FROM chunks
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s
                    """,
                    (qvec, qvec, limit),
                )
            rows = cur.fetchall()

    if not rows:
        return []

    if use_rerank and len(rows) > 1:
        pairs = [(query.strip(), row["content"]) for row in rows]
        model_name = settings.retrieval_rerank_model
        scores = rerank_scores(query.strip(), pairs, model_name)
        # Sort by score descending (higher = more relevant), take top k
        indexed = list(zip(scores, rows, strict=True))
        indexed.sort(key=lambda x: x[0], reverse=True)
        rows = [r for _, r in indexed[:k]]
        scores_sorted = [s for s, _ in indexed[:k]]
        # Normalize reranker scores to [0,1] for consistency
        if scores_sorted:
            lo, hi = min(scores_sorted), max(scores_sorted)
            if hi > lo:
                scores_norm = [(s - lo) / (hi - lo) for s in scores_sorted]
            else:
                scores_norm = [1.0] * len(scores_sorted)
        else:
            scores_norm = []
        return _rows_to_chunks(rows, use_scores=scores_norm)
    else:
        return _rows_to_chunks(rows[:k])
