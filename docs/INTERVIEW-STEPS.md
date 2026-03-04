# Interview-ready: Why each step & what breaks if we skip it

Use this to explain your project in interviews. Each step has: **what we did**, **why we did it**, and **what breaks if we skip it**.

---

## Step 0 — Foundation (repo, config, health, tests)

### What we did
- Monorepo layout: `backend/`, `mcp/`, `infra/`, `frontend/`
- Backend: `pyproject.toml` (deps + Ruff, Mypy, Pytest), Pydantic Settings, Structlog, `/healthz` and `/readyz`, Docker Compose (Postgres + pgvector on port 5433)
- Quality gates: format, lint, type-check, tests

### Why (for interviewer)
- **Structure first**: So every feature has a clear place; no “tutorial soup.” Later when we add MCP or UI, we don’t refactor from scratch.
- **Config via env**: So we never commit secrets and can switch environments (local/dev/prod) without code changes.
- **Health vs readiness**: In K8s/containers, **liveness** = “process alive”, **readiness** = “dependencies up”. If we only had liveness, traffic could hit the app before DB is ready → 5xx and flaky deploys.
- **Tests without external deps**: So the suite is fast and deterministic; integration tests (with DB) we add separately.

### What breaks if we skip it
- No structure → messy coupling, hard to add MCP/workers/UI.
- No config discipline → secrets in repo, broken deploys.
- No readiness → unstable rollouts and hard-to-debug incidents.
- No tests → refactors (e.g. LangGraph changes) are scary and regressions slip.

---

## Step 1 — Core Chat API contract + request tracing

### What we did
- **API versioning**: All chat under `/v1` so we can add `/v2` later without breaking existing clients.
- **Stable request/response schema**: Pydantic models `ChatMessage`, `ChatRequest`, `ChatResponse` (messages, optional stream flag, message + citations + request_id).
- **Request correlation ID**: Middleware that reads `X-Request-ID` or generates a UUID, puts it on `request.state`, and sets `X-Request-ID` on the response. Response body also includes `request_id`.
- **POST /v1/chat**: Accepts the contract; returns a stub reply (no LLM yet) so the pipeline and tests are real. Streaming (e.g. SSE) is reserved for later; the schema is already “streaming-ready”.

### Why (for interviewer)
- **Version prefix (/v1)**: Lets us evolve the API (e.g. new fields, streaming) in v2 while keeping v1 stable. Without it, every change is a breaking change for clients.
- **Explicit schemas**: Pydantic gives validation, OpenAPI docs, and a single source of truth. Without it, frontend and backend drift, and bugs show up only at runtime.
- **Request ID everywhere**: One ID from request → logs → response. In production you correlate logs, traces, and user reports. Without it, debugging “this one failed request” in a sea of logs is painful.
- **Contract before implementation**: We locked the chat contract before wiring the LLM/agent. So when we add LangGraph, we only plug in the “brain”; we don’t redesign the API.

### What breaks if we skip it
- No /v1 → every change risks breaking clients; no clear “supported” version.
- No schemas → inconsistent payloads, weak validation, poor API docs.
- No request ID → hard to trace a single request across services and logs; incident resolution gets slower.
- No contract first → we’d rework the API when we add the agent, wasting time and risking inconsistencies.

---

## How to say it in an interview

- **“We built it in steps: first foundation and config, then the chat API contract and request tracing, so when we added the agent we only plugged in the orchestration.”**
- **“Health vs readiness: we use both so orchestrators don’t send traffic until dependencies are up.”**
- **“Every request gets a correlation ID in the header and body so we can trace it in logs and support.”**
- **“We version the API under /v1 so we can evolve to v2 without breaking existing integrations.”**

---

## Step 2 — Ingestion pipeline (knowledge base for RAG)

### What we did
- **Upload**: POST /v1/ingest with file upload (e.g. .txt, .md, .pdf) so documents enter the system via a single API.
- **Parse**: Extract plain text from each format (text/markdown = read file; PDF = pypdf). Parsers live in a dedicated module so we can add more types later.
- **Chunk**: Split text into fixed-size pieces with overlap (e.g. 512 chars, 50 overlap) so retrieval returns relevant *sections*, not whole docs.
- **Embed**: Convert each chunk to a vector with sentence-transformers (local model, e.g. all-MiniLM-L6-v2). No external API; runs on your machine.
- **Store**: Save chunks + vectors in Postgres using the pgvector extension (table: document_id, chunk_index, content, embedding, metadata). This is the index the retriever will query in Step 3.

### Why (for interviewer)
- **Ingestion = building the knowledge base.** RAG is Retrieve + Generate; without an index of chunks and vectors, there is nothing to retrieve. So ingestion is the foundation.
- **Chunking**: So we retrieve precise passages, not entire documents. Overlap avoids cutting meaning at boundaries.
- **Embeddings**: So we can do *semantic* search (“chunks similar in meaning to the question”), not just keyword match. That’s what makes RAG answers relevant.
- **Postgres + pgvector**: One database for metadata and vectors; ACID, backups, and filters (e.g. by document/source) for later ACLs and multi-tenancy.

### What breaks if we skip it
- No ingestion → no index → RAG has nothing to read from; the agent can’t be grounded in your docs.
- No chunking → we’d store whole docs; retrieval would be noisy and waste context window.
- No embeddings → only keyword search; retrieval quality would be weak.
- No durable store → no scalable, persistent knowledge base; we’d recompute or keep everything in memory.

**Full “what we’re building and why” for Step 2:** [docs/STEP2-WHAT-WE-ARE-BUILDING.md](STEP2-WHAT-WE-ARE-BUILDING.md)

---

---

## How to test Step 2 (Postman)

1. Start infra: `docker compose up -d`
2. Install backend deps (includes sentence-transformers; first run may download the model): `cd backend && pip install -e ".[dev]"`
3. Run API: `make backend-dev`
4. In Postman: **POST** `http://localhost:8000/v1/ingest`, Body → form-data, key `file` (type File), choose a `.txt` or `.md` or `.pdf` file. Send. You should get `{ "document_id": "...", "chunks_stored": N, "filename": "..." }`.

---

## Step 3 — Retrieval + citations

### What we did
- **Semantic search**: Embed the user query with the same model as ingestion, then run pgvector similarity search (`embedding <=> query_vector`) to get top‑k chunks.
- **Citations**: Each retrieved chunk is returned with `document_id` and `metadata` (e.g. filename) so the agent and UI can show "Source: …".
- **Optional document filter**: Restrict search to specific document IDs (for scoped Q&A).
- **Retrieve API**: POST /v1/retrieve with `query` and optional `top_k`, `document_ids`; response = list of chunks with content + citations. Same retriever is used in code by the agent (Step 4).
- **Reranking (optional)**: Second-stage cross-encoder (e.g. BAAI/bge-reranker-base) reorders vector-search candidates for better precision; configurable via `RETRIEVAL_RERANK_ENABLED`, `RETRIEVAL_RERANK_MODEL`, `RETRIEVAL_RERANK_CANDIDATES`.

### Why (for interviewer)
- **Retrieve = the "read" path from the index.** RAG is Retrieve + Generate; without retrieval the agent has nothing to ground the answer in.
- **Same embedding model as ingestion**: Query and chunks live in the same vector space, so "similar meaning" = close vectors.
- **Citations**: Traceability and grounding; users see where the answer came from; we can prompt the LLM to only use listed sources.

### What breaks if we skip it
- No retrieval → agent can't read from your docs; no RAG.
- No citations → no way to show or enforce sources; weaker trust and audit.

**Full “what we’re building and why” for Step 3:** [docs/STEP3-WHAT-WE-ARE-BUILDING.md](STEP3-WHAT-WE-ARE-BUILDING.md)

---

## How to test Step 3 (Postman)

- **POST** `http://localhost:8000/v1/retrieve` with JSON body: `{ "query": "your question here", "top_k": 5 }`. Optional: `"document_ids": ["uuid1", "uuid2"]` to limit to those docs. Response: list of `{ "content", "document_id", "metadata", "score" }`.

---

## Step 4 — LangGraph agent (orchestration)

### What we did
- **RAG graph**: LangGraph with nodes `normalize` → `retrieve` → `generate`. Shared state (`RAGState`: query, chunks, citations, answer) flows through the graph; no tools yet (Step 5 adds MCP).
- **Normalize**: Accepts the user query (already passed in state at invoke time); no transform in this step.
- **Retrieve**: Uses the same retriever as POST /v1/retrieve (semantic search + optional rerank); writes chunks and citation list into state.
- **Generate**: Builds a RAG prompt from chunks, calls Ollama (ChatOllama) with a “use only this context” system prompt, writes the answer into state.
- **Chat API**: POST /v1/chat takes the last user message, invokes the graph, returns `message`, `request_id`, and `citations`. Empty user message returns 400; RAG/LLM errors return 500.
- **Config**: `OLLAMA_BASE_URL`, `OLLAMA_MODEL` (e.g. `qwen2.5:7b-instruct`) in settings and `.env.example`. E2E chat requires Ollama running and model pulled; tests mock the graph so they pass without Ollama.

### Why (for interviewer)
- **Orchestration in one place**: The graph is the single definition of “what happens for a chat”: normalize → retrieve → generate. Adding tools (Step 5) means adding nodes/edges, not scattering logic across routes.
- **Agentic vs “an agent”**: We use “agentic” to mean stepwise, stateful flow (normalize → retrieve → generate) that we can extend with tools and branching; we’re not yet a full “agent” with tools.
- **LangGraph**: Explicit state and edges make the pipeline testable and explainable; we can add conditionals (e.g. “if no chunks, skip generate”) or tool-call nodes later without rewriting the API.

### What breaks if we skip it
- No graph → chat would be a one-off “retrieve + prompt LLM” in the route; adding tools or branching would be ad hoc and hard to test.
- No shared state → each step would re-fetch or re-parse; no single place to add observability or conditional edges.

**Full tutorial (orchestration, agentic AI, multi-agent in LangGraph, Step 4 design):** [docs/STEP4-AGENTIC-AI-LANGGRAPH-TUTORIAL.md](STEP4-AGENTIC-AI-LANGGRAPH-TUTORIAL.md)

---

## How to test Step 4 (Postman)

1. **Prereqs**: Infra and backend running (`docker compose up -d`, `make backend-dev`). **Ollama** running locally with the configured model (e.g. `ollama run qwen2.5:7b-instruct` or ensure the model is pulled). Optionally ingest at least one document (Step 2) so the retriever has chunks to return.
2. **POST** `http://localhost:8000/v1/chat` with JSON body:
   - `{ "messages": [ { "role": "user", "content": "What is this document about?" } ], "stream": false }`
3. **Expected**: `200` with body containing `message` (the RAG answer), `citations` (list of source filenames/document IDs), and `request_id`. If no docs are ingested, the answer may say it has no relevant documents; if Ollama is down or the model is missing, you’ll get `500`.
4. **Optional**: Send an empty or whitespace-only user message to confirm `400`.

---

## Step 5 — Tool-calling (agent can use tools)

### What we did
- **Tools**: Added `search_documents(query)` (searches ingested chunks via the same retriever) and `get_current_time()` (returns current UTC time) in `app/agent/tools.py` as LangChain tools.
- **Generate node**: The LLM is called with `bind_tools(tools)`. If the model returns **tool_calls**, we append that AIMessage and route to the **tools** node; otherwise we set the final answer and go to END.
- **ToolNode**: LangGraph’s prebuilt `ToolNode` runs the requested tools and appends `ToolMessage`(s) to state; then we loop back to **generate** so the LLM can see tool results and produce a final answer (or call more tools).
- **Flow**: normalize → retrieve → generate → (if tool_calls) tools → generate (loop) → … → END. No separate MCP server yet; tools are in-process. MCP servers can be added later by exposing the same tools via MCP or by discovering MCP tools and registering them with the agent.

### Why (for interviewer)
- **Tools** let the agent do more than RAG: e.g. “What time is it?” → `get_current_time`; “Search again for X” → `search_documents`. The graph stays one place for orchestration.
- **Conditional edge** keeps the flow explicit: tool_calls → execute → back to LLM; no tool_calls → end.

### What breaks if we skip it
- No tools → agent can only answer from RAG context; no “live” actions (time, extra search, etc.). Adding tools later would mean scattering logic elsewhere.

---

## What’s next

- **MCP servers**: Run tools via Model Context Protocol (external MCP servers) instead of or in addition to in-process tools.
- Further steps: streaming, eval, frontend, etc.
