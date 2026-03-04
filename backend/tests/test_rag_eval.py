"""Simple RAG eval-style test for interview story.

This does NOT hit the real vector DB. Instead it patches the retriever so we
control the context and can assert that the agent:
- uses retrieved context to answer correctly
- returns at least one citation.
"""

from __future__ import annotations

from unittest.mock import patch

from app.agent import run_rag_graph
from app.retrieval.schemas import RetrievedChunk


@patch("app.agent.graph.retrieve")
def test_rag_uses_retrieved_context_and_returns_citation(mock_retrieve: object) -> None:
    # Arrange: pretend retrieval found a chunk with the fact we care about.
    mock_retrieve.return_value = [
        RetrievedChunk(
            content="The capital of France is Paris.",
            document_id="doc-capitals",
            metadata={"filename": "world_facts.txt"},
            score=0.99,
        )
    ]

    question = "What is the capital of France?"

    # Act: run the full agent graph (normalize → retrieve → generate).
    # This will call the real LLM via Ollama, but with our fixed context.
    answer, citations, _thread_id = run_rag_graph(question)

    # Assert: answer should mention "Paris" and we should have at least one citation.
    # We keep this loose because different models phrase things differently.
    normalized = (answer or "").lower()
    assert "paris" in normalized
    assert citations
