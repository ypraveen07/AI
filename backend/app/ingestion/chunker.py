"""
Chunk: split long text into smaller pieces with overlap.

Why: We retrieve relevant *sections*, not whole docs. Fixed size + overlap keeps
meaning at boundaries and fits context window. Without chunking, retrieval is noisy.
"""

from __future__ import annotations


def chunk_text(
    text: str,
    chunk_size: int = 512,
    overlap: int = 50,
) -> list[str]:
    """
    Split text into chunks of at most chunk_size characters, with overlap
    characters shared between consecutive chunks. Empty text returns [].
    """
    if not text or not text.strip():
        return []
    if overlap >= chunk_size:
        overlap = max(0, chunk_size - 1)
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        if chunk.strip():
            chunks.append(chunk.strip())
        start = end - overlap
    return chunks
