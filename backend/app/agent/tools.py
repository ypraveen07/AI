"""Tools the RAG agent can call (Step 5)."""

from __future__ import annotations

from datetime import UTC, datetime

from langchain_core.tools import tool

from app.core import get_settings
from app.retrieval import retrieve


@tool
def search_documents(query: str) -> str:
    """Search the ingested document chunks for relevant passages. Use this when you need to find or double-check information in the knowledge base."""
    if not (query or "").strip():
        return "Please provide a non-empty search query."
    settings = get_settings()
    chunks = retrieve(query=query.strip(), top_k=settings.retrieval_top_k)
    if not chunks:
        return "No matching passages found."
    parts = []
    for i, c in enumerate(chunks, 1):
        source = c.metadata.get("filename") or c.document_id
        parts.append(f"[{i}] (Source: {source})\n{c.content}")
    return "\n\n".join(parts)


@tool
def get_current_time() -> str:
    """Return the current date and time in UTC. Use when the user asks for today's date or the current time."""
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")


def get_agent_tools() -> list:
    """Return the list of tools to bind to the agent."""
    return [search_documents, get_current_time]
