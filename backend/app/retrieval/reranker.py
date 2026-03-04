"""
Reranking: second-stage cross-encoder to reorder retrieved chunks by relevance to the query.

Why: Vector search returns by embedding similarity; a cross-encoder scores (query, chunk) pairs
directly and often improves ordering. We fetch more candidates, rerank, then take top_k.
"""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sentence_transformers import CrossEncoder


def get_reranker(model_name: str) -> CrossEncoder:
    """Load the cross-encoder once and reuse."""

    return _load_reranker(model_name)


@lru_cache(maxsize=1)
def _load_reranker(model_name: str) -> CrossEncoder:
    from sentence_transformers import CrossEncoder

    return CrossEncoder(model_name)


def rerank(query: str, pairs: list[tuple[str, str]], model_name: str) -> list[float]:
    """
    Score (query, text) pairs with a cross-encoder. Returns one score per pair (higher = more relevant).
    """
    if not pairs:
        return []
    model = get_reranker(model_name)
    scores = model.predict(pairs)
    if hasattr(scores, "tolist"):
        return scores.tolist()
    return list(scores)
