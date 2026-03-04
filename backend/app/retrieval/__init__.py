"""
Retrieval: semantic search over the knowledge base (chunks + vectors) with citations.

Step 3: given a query, return top-k chunks with document_id and metadata for the agent (Step 4).
"""

from app.retrieval.retriever import retrieve
from app.retrieval.schemas import RetrievedChunk

__all__ = ["retrieve", "RetrievedChunk"]
