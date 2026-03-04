"""
LangGraph RAG: normalize → retrieve → generate (with optional tool calls) → return.

Uses server-side memory (checkpointer + add_messages). The generate node can ask
for tools (search_documents, get_current_time); ToolNode executes them and feeds
results back before a final answer.
"""

from __future__ import annotations

import uuid
from typing import Any, cast

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.constants import END, START
from langgraph.graph import StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.agent.state import RAGState
from app.agent.tools import get_agent_tools
from app.core import get_settings
from app.core.logging import get_logger
from app.retrieval import retrieve


def _messages_to_dicts(messages: list[BaseMessage]) -> list[dict]:
    """Convert list of BaseMessage to list of {role, content} for rewrite helper."""
    out: list[dict] = []
    for m in messages:
        content = (getattr(m, "content", "") or "").strip()
        if isinstance(m, HumanMessage):
            out.append({"role": "user", "content": content})
        elif isinstance(m, AIMessage):
            out.append({"role": "assistant", "content": content})
    return out


def _rewrite_query_with_history(query: str, messages: list[dict]) -> str:
    """Rewrite the last user message into a standalone search query using conversation context."""
    if not messages or not query.strip():
        return query.strip()
    settings = get_settings()
    llm = ChatOllama(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        temperature=0.0,
    )
    conv: list[BaseMessage] = []
    for m in messages:
        role = (m.get("role") or "").lower()
        content = (m.get("content") or "").strip()
        if not content:
            continue
        if role == "user":
            conv.append(HumanMessage(content=content))
        elif role == "assistant":
            conv.append(AIMessage(content=content))
    if not conv:
        return query.strip()
    system = (
        "You are a query rewriter. Given a conversation and the last user message, "
        "output a single standalone search query that could be used to find relevant passages in a document database. "
        "Include any entities or topics the last message refers to (e.g. 'both' -> the two things just discussed). "
        "Output only the rewritten query, no explanation or quotes."
    )
    prompt = [SystemMessage(content=system)] + conv
    response = llm.invoke(prompt)
    raw = getattr(response, "content", response)
    rewritten = (raw if isinstance(raw, str) else str(response)).strip()
    return rewritten or query.strip()


def _normalize(state: RAGState) -> dict:
    """Set query from last user message; optionally rewrite using conversation history."""
    messages: list[BaseMessage] = state.get("messages") or []
    query = ""
    for m in reversed(messages):
        if isinstance(m, HumanMessage):
            query = (getattr(m, "content", "") or "").strip()
            break
    if not query:
        return {"query": "", "rewritten_query": ""}
    settings = get_settings()
    max_messages = max(0, settings.chat_history_max_messages)
    if max_messages > 0 and len(messages) > 1:
        history_dicts = _messages_to_dicts(messages)
        rewritten = _rewrite_query_with_history(query, history_dicts)
        return {"query": query, "rewritten_query": rewritten}
    return {"query": query, "rewritten_query": query}


def _retrieve(state: RAGState) -> dict:
    """Run semantic search using rewritten query; put chunks and citations into state."""
    query = (state.get("rewritten_query") or state.get("query") or "").strip()
    if not query:
        return {"chunks": [], "citations": [], "answer": "No question provided."}
    settings = get_settings()
    chunks = retrieve(query=query, top_k=settings.retrieval_top_k)
    citations = []
    seen: set[str] = set()
    for c in chunks:
        name = c.metadata.get("filename") or c.document_id
        if name and name not in seen:
            seen.add(name)
            citations.append(name)
    return {
        "chunks": [
            {"content": c.content, "document_id": c.document_id, "metadata": c.metadata}
            for c in chunks
        ],
        "citations": citations,
    }


def _generate(state: RAGState) -> dict:
    query = state.get("query") or ""
    chunks = state.get("chunks") or []
    history: list[BaseMessage] = state.get("messages") or []
    settings = get_settings()
    llm = ChatOllama(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        temperature=0.2,
    )
    if chunks:
        context = "\n\n---\n\n".join(c.get("content", "") for c in chunks)
        system = (
            "Answer the user's question using the context below when relevant. "
            "If the context does not contain enough information, say so or use tools. "
            "Do not make up facts. "
            "Use conversation history to resolve references (e.g. 'both', 'they'). "
            "You have tools: search_documents (search ingested docs), "
            "get_current_time (current UTC time)."
        )
        system_content = f"{system}\n\nContext:\n{context}"
    else:
        system_content = (
            "No document context for this turn. Use tools if needed: "
            "search_documents to search ingested docs, get_current_time for current UTC time. "
            "Answer briefly; do not make up facts."
        )
    messages_for_llm: list[BaseMessage] = [
        SystemMessage(content=system_content),
        *history,
    ]
    tools = get_agent_tools()
    llm_with_tools = llm.bind_tools(tools)
    response = llm_with_tools.invoke(messages_for_llm)
    tool_calls = getattr(response, "tool_calls", None) or []
    if tool_calls:
        # ToolNode will execute these and append ToolMessages; we loop back to generate.
        return {"messages": [response]}
    raw = getattr(response, "content", response)
    answer = (raw if isinstance(raw, str) else str(response)) or ""
    msg = AIMessage(content=answer)
    return {"answer": answer, "messages": [msg]}


def _route_after_generate(state: RAGState) -> str:
    """Route to tools node if last message has tool_calls, else END."""
    return tools_condition(cast(dict[str, Any], state), messages_key="messages")


def _build_graph() -> CompiledStateGraph[RAGState, Any, Any, Any]:
    """Build and compile the RAG graph with in-memory checkpointer and tool-calling."""
    memory = InMemorySaver()
    tool_node = ToolNode(get_agent_tools(), messages_key="messages")
    graph = StateGraph(RAGState)
    graph.add_node("normalize", _normalize)
    graph.add_node("retrieve", _retrieve)
    graph.add_node("generate", _generate)
    graph.add_node("tools", tool_node)
    graph.add_edge(START, "normalize")
    graph.add_edge("normalize", "retrieve")
    graph.add_edge("retrieve", "generate")
    graph.add_conditional_edges(
        "generate",
        _route_after_generate,
        {"tools": "tools", "__end__": END},
    )
    graph.add_edge("tools", "generate")
    return graph.compile(checkpointer=memory)


_compiled: CompiledStateGraph[RAGState, Any, Any, Any] | None = None


def _get_graph() -> CompiledStateGraph[RAGState, Any, Any, Any]:
    global _compiled
    if _compiled is None:
        _compiled = _build_graph()
    return _compiled


def run_rag_graph(query: str, thread_id: str | None = None) -> tuple[str, list[str], str]:
    """
    Run the RAG graph for one user query. Conversation history is stored per thread_id.

    thread_id: if provided, previous messages for this thread are loaded and the new
    turn is appended. If not provided, a new thread_id is generated and returned.
    Returns (answer, citations, thread_id_used).
    """
    log = get_logger().bind(component="rag_graph")
    graph = _get_graph()
    thread_id_used = thread_id or str(uuid.uuid4())
    config: RunnableConfig = {"configurable": {"thread_id": thread_id_used}}
    initial: RAGState = {"messages": [HumanMessage(content=query)]}

    log.info(
        "rag_graph_start",
        thread_id=thread_id_used,
        query=query,
    )
    final = graph.invoke(initial, config)
    answer = final.get("answer") or ""
    citations = list(final.get("citations") or [])
    rewritten_query = final.get("rewritten_query") or ""
    chunks = final.get("chunks") or []
    log.info(
        "rag_graph_end",
        thread_id=thread_id_used,
        query=query,
        rewritten_query=rewritten_query,
        retrieved_chunks=len(chunks),
        citation_sources=citations,
    )
    return answer, citations, thread_id_used
