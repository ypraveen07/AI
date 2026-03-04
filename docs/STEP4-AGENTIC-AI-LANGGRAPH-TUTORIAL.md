# Step 4 — Agentic AI orchestration with LangGraph (complete tutorial + our project design)

This document is meant to remove confusion around:

- **What orchestration is** (and why it matters in production)
- **What “agentic AI” means** (vs “an AI agent”)
- **Why LangChain + LangGraph**
- **How multiple agents communicate** using LangGraph
- **What we will build in Step 4** in *this repo* (fully local)

If you can explain Step 4 well, you can handle most “Agentic AI / RAG / LangGraph” interview questions.

---

## 0) Where we are right now (Steps 0–3 recap)

We already have:

- **Step 2 (Ingestion)**: `POST /v1/ingest` builds a knowledge base:
  - parse → chunk → embed → store in Postgres+pgvector.
- **Step 3 (Retrieval)**: `POST /v1/retrieve`:
  - embed query → vector search → (optional) **rerank** → return chunks with citations (document_id + metadata).
- **Step 1 (Chat contract)**: `POST /v1/chat` exists, but it’s still a **stub** echo.

So we have the **knowledge base** and the **search**. Now we need the **brain** that uses them to answer.

That “brain wiring” is Step 4.

---

## 1) Glossary (interview-safe definitions)

### LLM
The language model that generates text. In our project, it will be **local** (Ollama).

### RAG (Retrieval-Augmented Generation)
LLM answers using **retrieved context** (chunks from your docs) so the answer is grounded and can include citations.

### Orchestration
**Orchestration** = how you structure the steps of an AI system:

- what happens first / second / third,
- branching decisions (“if question needs tools → do tool call”),
- retries,
- stopping conditions (avoid infinite loops),
- passing state between steps,
- observability (what happened, where it failed).

In production, orchestration is how you make AI behavior **reliable and debuggable**.

### “AI agent”
An **agent** is typically: *LLM + tools + loop*.

Example: “Given a goal, the agent can plan, call tools, observe results, and iterate.”

### “Agentic AI”
**Agentic AI** is broader than “an agent.” It means your system uses **agent-like behaviors** (routing, planning, tool-use, reflection, multi-step reasoning) **as part of a controlled workflow**.

So:

- **AI agent** = a component (a specific agent)
- **Agentic AI** = a style of building systems (often using multiple components, not necessarily one autonomous loop)

In interviews, phrase it like this:

> “Agentic AI is a workflow design where the model can take actions (retrieve, call tools, verify), but inside guardrails and deterministic orchestration.”

---

## 2) Non-agentic RAG vs Agentic RAG (why “agentic” at all?)

### A) Non-agentic RAG (simple chain)
The simplest RAG pipeline is:

1. Retrieve top-k chunks
2. Stuff them into a prompt
3. Ask the LLM to answer

This is often enough for:
- simple Q&A
- small corpora
- low-stakes apps

**Pros**
- easy to implement
- predictable latency

**Cons**
- no routing (everything treated the same)
- limited error recovery (“retrieval was bad”)
- no tool use
- harder to scale behavior as features grow

### B) Agentic RAG (controlled multi-step behavior)
Agentic RAG adds structured decisions and loops:

- **Router**: decide “RAG answer” vs “needs clarifying question” vs “tool call”
- **Query rewrite**: improve retrieval quality
- **Rerank**: improve ordering of retrieved chunks
- **Verification**: check grounding; if unsupported, re-retrieve or say “I don’t know”
- **Tool use** (later Step 5 via MCP): call external actions safely

**Pros**
- better answer quality
- better reliability and safety (guardrails)
- scalable behavior as you add features

**Cons**
- more moving parts
- must control loops and state (or it becomes chaotic)

### “What if we don’t use agentic AI here?”
You still can ship a system (simple RAG chain), but you lose:

- robust handling of edge cases (bad retrieval, missing context)
- structured extensibility (tools, multi-agent)
- clearer observability (“which step failed?”)

This repo is meant to be **production-grade + interview-ready**, so we deliberately show controlled agentic design.

---

## 3) Why LangChain and why LangGraph?

### Why LangChain
LangChain is useful as “plumbing”:

- prompt templates
- message types
- LLM wrappers (Ollama, etc.)
- standard interfaces for tools/retrievers

**If we don’t use it:** we can write everything ourselves, but we lose:
- standard abstractions
- ecosystem integrations
- faster iteration

### Why LangGraph (the orchestration engine)
LangGraph is for **stateful, testable agent workflows**. Think of it as:

> “A workflow graph (state machine) where each node is a function, and edges represent controlled transitions.”

LangGraph gives you:

- **Explicit state** (typed state object that moves through nodes)
- **Conditional branching** (router nodes)
- **Loops with stop conditions** (verification/retry)
- **Separation of concerns** (retrieve node vs generate node)
- **Debuggability** (you can trace what nodes ran)

**If we don’t use it:** you typically end up with:
- one large function with if/else spaghetti
- hidden loops
- hard-to-test behavior

In interviews, “LangGraph” signals you can design agent systems with **control**.

---

## 4) Orchestration fundamentals (how to think about graphs)

### A graph has:
- **State**: a dictionary/model holding everything the workflow needs (messages, query, retrieved chunks, citations, etc.).
- **Nodes**: pure-ish functions that transform state (retrieve, generate, verify).
- **Edges**: what runs next (fixed edge or conditional).
- **Entry point** and **finish point**.

### Key principle
Keep nodes simple:

- node inputs: state
- node outputs: state updates
- nodes should be testable in isolation

This is how “production level” agent systems are built.

---

## 5) Our Step 4 design (the exact graph we will implement)

### Goal
Make `POST /v1/chat` produce a **real grounded answer** from your uploaded docs.

### The minimal LangGraph we’ll implement

1. **Normalize input**
   - Extract the latest user message as the query.
2. **Retrieve**
   - Call our Step 3 retriever → get chunks + citations.
3. **Generate**
   - Build a prompt with the retrieved chunks and ask the local LLM (Ollama) to answer.
4. **Return**
   - Return answer + citations (filename/document_id) in the existing response schema.

### Optional “senior” nodes (we can add after minimal works)
- **Router** (intent classification): RAG vs small talk vs ask clarifying question
- **Query rewrite**: rewrite user query for better retrieval
- **Verifier**: check if answer cites sources; if not, re-retrieve or respond “not found”

### Mermaid view (mental model)

```mermaid
flowchart TD
  A[Input] --> B[Normalize]
  B --> C[Retrieve]
  C --> D[Generate (Ollama)]
  D --> E[Return]
```

Later, with verification loop:

```mermaid
flowchart TD
  A[Input] --> B[Normalize]
  B --> C[Retrieve]
  C --> D[Generate]
  D --> V{Grounded?}
  V -- yes --> E[Return]
  V -- no --> C
```

---

## 6) How “multiple agents” communicate in LangGraph

LangGraph doesn’t require “agents talking like people.” Instead, they communicate via:

- **Shared state**
- **Message passing** (writing messages into state)
- **Handoffs** (one node decides which specialized agent node runs next)

### Common multi-agent patterns

#### Pattern 1: Supervisor / Worker
- Supervisor decides what needs to happen.
- Worker executes a specialized task.

Example:
- Supervisor routes: “need retrieval” → RetrievalWorker
- Supervisor routes: “need summarization” → SummarizerWorker

Communication: supervisor writes `task_type` into state; worker writes `result` into state.

#### Pattern 2: Debate / Consensus (advanced)
- Two different “agents” produce answers.
- A judge node selects the best grounded one.

This is powerful but expensive; we usually avoid unless needed.

#### Pattern 3: Tool agent
- A tool agent calls tools (Step 5 MCP) with a strict allowlist.
- The main agent asks tool agent to act.

Communication: main writes “tool_request” into state; tool agent writes “tool_result”.

### Why multi-agent is not step 4 “must-have”
For our repo, multi-agent is a **nice extension**, but not required to ship. Step 4 focuses on:

- A single orchestrated RAG flow
- In Step 5, tools (MCP)
- In Step 6+, we can add specialized agents

---

## 7) Why this is “production level”

Production systems need:

- **Predictable control flow** (no infinite loops)
- **Explicit state** (what the system knew at each step)
- **Auditability** (citations, traces)
- **Testability** (node-level tests)

LangGraph is a framework that encourages exactly that structure.

---

## 8) What Step 4 will change in our API

### Before Step 4
`POST /v1/chat` returns an “echo stub.”

### After Step 4
`POST /v1/chat` will:

1. take the user question,
2. call `retrieve(...)`,
3. call Ollama to generate an answer using retrieved chunks,
4. return:
   - assistant message
   - citations (filenames/document_ids)
   - request_id

So you can ask:
> “What technologies are in my resume?”

and it answers grounded in your uploaded PDF with sources.

---

## 9) Practical guide: How to run Step 4 locally (fully free)

### Install Ollama
Install from the official installer, then verify:

```bash
ollama --version
ollama serve
```

### Pull a local model (example)

```bash
ollama pull qwen2.5:7b-instruct
```

### Env config (example)
In `.env` (or environment variables):

- `OLLAMA_BASE_URL=http://localhost:11434`
- `OLLAMA_MODEL=qwen2.5:7b-instruct` (we will add this setting in Step 4)

### Run backend

```bash
make backend-dev
```

### Test in Postman
- Upload docs: `POST /v1/ingest`
- Retrieve: `POST /v1/retrieve`
- Chat: `POST /v1/chat` → now it will do “retrieve + generate”.

---

## 10) Interview Q&A (quick answers)

### Q: “Why do you need orchestration?”
Because AI systems are multi-step and failure-prone (bad retrieval, hallucinations, tool errors). Orchestration makes behavior **explicit, testable, and debuggable**.

### Q: “Why LangGraph specifically?”
It’s a graph/state-machine approach with explicit state and branching/loops. It prevents “prompt spaghetti” and scales to agent workflows cleanly.

### Q: “What is agentic AI in your project?”
It’s a controlled workflow where the model can:
- retrieve from your docs,
- optionally rerank,
- generate grounded answers,
- later use tools (MCP),
all inside guardrails.

### Q: “Difference between agent and agentic AI?”
Agent = one component (LLM + tools + loop). Agentic AI = system-level design using agent-like behaviors under orchestration.

### Q: “How do multiple agents communicate?”
Not by “chatting,” but by **shared state** and **handoffs**—a supervisor routes to specialized nodes; results are written back into state.

---

## 11) What you should approve before we code Step 4

We will implement Step 4 in two phases:

### Phase 4A (minimal, ship it)
- LangGraph with nodes: normalize → retrieve → generate → return
- Ollama LLM call (fully local)
- `/v1/chat` uses the graph and returns citations

### Phase 4B (senior extras)
- router node (intent)
- verifier loop (grounding)
- query rewrite

Once you say “Approved: Step 4A”, we implement 4A first.

