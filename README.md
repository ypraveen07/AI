## What we’re building

This repo is a **fully-local (zero cost) Production-Grade Agentic RAG Platform**.
It’s designed to be:

- **Production-shaped**: clear boundaries, strict config, lint/type/test gates, Dockerized infra.
- **Interview-ready**: every major decision has a “why”, “trade-offs”, and “what breaks if we skip it” (see [docs/INTERVIEW-STEPS.md](docs/INTERVIEW-STEPS.md)).
- **Modern GenAI**: LangChain + LangGraph orchestration, MCP tool protocol, RAG with citations, eval-ready.

We will build it step-by-step, and only move to the next step after you agree.

## Architecture (high level)

- **`backend/`**: FastAPI service that hosts:
  - the HTTP API (chat, ingestion, retrieval)
  - the LangGraph agent runtime (state machine orchestration)
  - integrations (vector store, embeddings, Ollama)
- **`mcp/`**: MCP servers (tool providers) the agent can call in a standardized way.
- **`infra/`**: local infra definitions (Postgres + pgvector, etc.).
- **`frontend/`**: web UI (added later).

## Why “production-shaped” from day 1

In AI apps, “it works on my machine” is easy; what’s hard is **reliability and evolvability**:

- **Reproducibility**: consistent environments and dependencies.
- **Safety**: prevent prompt injection from causing unsafe tool calls.
- **Observability**: trace runs, measure latency/cost/retrieval quality.
- **Testability**: unit tests for graph nodes and deterministic behaviors.

That’s why we start with structure, config, linting, typing, and tests.

## Local-first (free) runtime choices

- **LLM**: Ollama (runs local models)
- **Embeddings**: sentence-transformers (local)
- **Vector store**: Postgres + pgvector

No paid APIs required.

## Quickstart (Step 0 + Step 1)

### Prereqs

- Python 3.11+ (3.12 recommended)
- Docker + Docker Compose
- (Soon) Ollama installed locally (for LLM). Not required for Step 0.

### Start local infra (Postgres + pgvector)

```bash
docker compose up -d
```

By default Postgres will be exposed on **`localhost:5433`** (to avoid clashing with an existing host Postgres on `5432`).
You can override the host port by setting `POSTGRES_PORT` (see `.env.example`).

### Create a virtualenv and install backend deps

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e ".[dev]"
```

### Run the API

```bash
make -C .. backend-dev
```

Then open `http://localhost:8000/healthz`. Try the chat API: `POST http://localhost:8000/v1/chat` with body `{"messages":[{"role":"user","content":"Hi"}],"stream":false}`. Response includes `message`, `request_id`, and `citations`; `X-Request-ID` is set on the response.

### Run quality gates

```bash
make -C .. backend-check
```

## What’s next

- **Step 1 (done)**: Core chat API contract (`POST /v1/chat`), request ID middleware, stable schemas.
- **Step 2 (done)**: Ingestion pipeline: `POST /v1/ingest` (file upload → parse → chunk → embed → store). See [docs/STEP2-WHAT-WE-ARE-BUILDING.md](docs/STEP2-WHAT-WE-ARE-BUILDING.md).
- **Step 3 (done)**: Retrieval + citations: `POST /v1/retrieve` (semantic search over chunks, optional rerank). See [docs/STEP3-WHAT-WE-ARE-BUILDING.md](docs/STEP3-WHAT-WE-ARE-BUILDING.md).
- **Step 4 (done)**: LangGraph agent: normalize → retrieve → generate; `/v1/chat` runs the graph and returns answer + citations. See [docs/STEP4-AGENTIC-AI-LANGGRAPH-TUTORIAL.md](docs/STEP4-AGENTIC-AI-LANGGRAPH-TUTORIAL.md) and [docs/INTERVIEW-STEPS.md](docs/INTERVIEW-STEPS.md).
- **Step 5 (done)**: Tool-calling: agent can call `search_documents` and `get_current_time`; LangGraph ToolNode + conditional edges. See [docs/INTERVIEW-STEPS.md](docs/INTERVIEW-STEPS.md). Next: MCP servers, streaming, eval.

