"""State schema for the RAG LangGraph (normalize → retrieve → generate)."""

from __future__ import annotations

from typing import Annotated, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class RAGState(TypedDict, total=False):
    """State passed between graph nodes. With checkpointer, messages is appended per turn."""

    messages: Annotated[list[BaseMessage], add_messages]  # conversation history (reducer appends)
    query: str
    rewritten_query: str  # standalone query used for retrieval (after rewrite from history)
    chunks: list[dict]
    citations: list[str]
    answer: str
