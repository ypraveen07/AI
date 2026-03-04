"""Chat API: RAG via LangGraph (normalize → retrieve → generate)."""

from __future__ import annotations

from typing import AsyncIterator

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.agent import run_rag_graph
from app.core.logging import get_logger
from app.schemas.chat import ChatMessage, ChatRequest, ChatResponse

router = APIRouter()


@router.post("", response_model=ChatResponse)
def chat_post(
    request: Request,
    body: ChatRequest,
    x_thread_id: str | None = Header(None, alias="X-Thread-ID"),
) -> ChatResponse | StreamingResponse:
    """
    Chat completion.

    - Non-streaming (default): returns a full `ChatResponse` JSON.
    - Streaming (`stream=true`): streams the assistant's reply as plain text.
    """
    log = get_logger().bind(route="chat_post")
    request_id: str = getattr(request.state, "request_id", "") or ""
    last_user = next((m.content for m in reversed(body.messages) if m.role == "user"), "").strip()
    if not last_user:
        raise HTTPException(status_code=400, detail="No user message in request.")
    thread_id = body.thread_id or x_thread_id
    log = log.bind(request_id=request_id or None, thread_id=thread_id or None)
    log.info("chat_request", last_user=last_user, stream=body.stream)
    try:
        answer, citations, thread_id_used = run_rag_graph(last_user, thread_id=thread_id)
    except Exception as e:
        log.error("chat_error", error=str(e))
        raise HTTPException(status_code=500, detail=f"RAG failed: {e!s}") from e

    final_answer = answer or "I couldn't generate an answer."

    if not body.stream:
        log.info(
            "chat_response",
            mode="json",
            answer_preview=final_answer[:120],
            citations=citations,
            thread_id=thread_id_used,
        )
        return ChatResponse(
            message=ChatMessage(role="assistant", content=final_answer),
            request_id=request_id,
            citations=citations,
            thread_id=thread_id_used,
        )

    async def answer_stream() -> AsyncIterator[bytes]:
        # Simple chunked streaming over the final answer; real token streaming
        # would come from the underlying LLM/graph.
        text = final_answer
        chunk_size = 64
        for start in range(0, len(text), chunk_size):
            yield text[start : start + chunk_size].encode("utf-8")

    response = StreamingResponse(answer_stream(), media_type="text/plain; charset=utf-8")
    if request_id:
        response.headers["X-Request-ID"] = request_id
    response.headers["X-Thread-ID"] = thread_id_used
    log.info(
        "chat_response",
        mode="stream",
        answer_preview=final_answer[:120],
        citations=citations,
        thread_id=thread_id_used,
    )
    return response
