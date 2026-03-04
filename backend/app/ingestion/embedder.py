"""
Embed: turn chunk text into vectors with sentence-transformers (local).

Why: Semantic search = "chunks similar in meaning to the question." Embeddings
encode meaning; we run the model locally so no API cost and no key required.
"""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer


def get_embedder(model_name: str) -> SentenceTransformer:
    """Load the sentence-transformers model once and reuse (heavy to load)."""
    return _load_model(model_name)


@lru_cache(maxsize=1)
def _load_model(model_name: str) -> SentenceTransformer:
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(model_name)


def embed_texts(model_name: str, texts: list[str]) -> list[list[float]]:
    """Return one embedding vector per input text (list of floats, length = model dim)."""
    if not texts:
        return []
    model = get_embedder(model_name)
    vectors = model.encode(texts, convert_to_numpy=True)
    return [v.tolist() for v in vectors]
