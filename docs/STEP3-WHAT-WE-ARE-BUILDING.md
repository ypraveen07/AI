# Step 3 — Retrieval + citations: what we're building and why

This explains **what** we're building in Step 3, **why** each part exists, and **what breaks** if we skip it. Use it for interviews and to understand the code.

---

## What we're developing (one sentence)

We're building **retrieval**: given the user's question, find the most relevant **chunks** from the knowledge base (Step 2) and return them **with citations** (document id, filename, etc.) so the agent (Step 4) can answer from your docs and show sources.

---

## Why we need this step

- **RAG** = **R**etrieve + **G**enerate. Step 2 gave us the index; Step 3 is the **Retrieve** part.
- The agent (Step 4) will: take the user question → **call the retriever** → get top chunks + citations → pass them to the LLM → generate an answer with sources.
- Without retrieval we'd have no way to "read" from the knowledge base. Without citations we couldn't say "this came from document X."

**In short:** Step 3 is the "search" that turns a question into a shortlist of grounded, citable chunks for the LLM.

---

## What we're building (pieces)

### 1. Semantic search (vector similarity)

**What we're doing:**  
We take the **user's question**, embed it with the **same model** we used for ingestion (e.g. `all-MiniLM-L6-v2`). We then run a **similarity search** in Postgres (pgvector): "chunks whose embedding is closest to the question embedding." We return the top‑k chunks (e.g. top 5).

**Why:**  
Same embedding space as ingestion → "similar meaning" = "close in vector space." So we get chunks that **match the intent** of the question, not just keywords.

**What breaks if we skip it:**  
We'd have no way to find relevant passages; the agent would have nothing to ground the answer in.

---

### 2. Citations (source for each chunk)

**What we're doing:**  
Each chunk in the DB already has `document_id` and `metadata` (e.g. filename). We return every retrieved chunk **with** that info: e.g. `{ "content": "...", "document_id": "...", "metadata": { "filename": "Y_Praveen_kumar_AI_ML_2026-1.pdf" } }`. The UI or the agent can then show "Source: Y_Praveen_kumar_AI_ML_2026-1.pdf".

**Why:**  
Users and auditors need to know **where** an answer came from. Citations also help the LLM stay grounded (we can prompt it to only use the listed sources).

**What breaks if we skip it:**  
No traceability; we can't show or enforce sources.

---

### 3. Optional filter by document(s)

**What we're doing:**  
We allow an optional filter: "only search inside these document IDs." So you can later support "answer from this folder" or "only from the PDF I just uploaded."

**Why:**  
Multi-doc setups need scoped search; it's a standard production feature.

**What breaks if we skip it:**  
We can only search the whole index; harder to scope answers later.

---

### 4. Retrieve API (for testing and for the agent)

**What we're doing:**  
We expose **POST /v1/retrieve** (or GET with query params) with `query` and optional `top_k`, `document_ids`. Response: list of chunks with content + citations. The LangGraph agent (Step 4) will call the same retriever **in code**; the HTTP endpoint is for testing and for a future UI that shows "sources".

**Why:**  
One retrieval function used everywhere; the API lets you try retrieval without going through chat.

**What breaks if we skip it:**  
We'd have to duplicate retrieval logic when we wire the agent.

---

## End-to-end flow

1. User (or agent) sends a **query** (e.g. "What is my experience in AI/ML?").
2. We **embed** the query with the same model as ingestion.
3. We **query Postgres**: `ORDER BY embedding <=> query_vector LIMIT top_k` (cosine distance in pgvector).
4. We return **chunks** with `content`, `document_id`, `metadata` (filename, etc.), and optionally a **score** (e.g. similarity).
5. Step 4 will pass these chunks to the LLM and format citations in the answer.

---

## Summary for interviews

- **What:** Retrieval = embed query → vector similarity search in pgvector → return top‑k chunks with citations (document_id, metadata).
- **Why:** RAG needs a "read" path from the index; citations give traceability and grounding.
- **What if we skip it:** The agent would have no way to pull relevant passages from your docs; no sources to show.

When we add Step 4 (LangGraph), the agent will call this retriever and then generate the answer from the returned chunks.

---

## Reranking (optional second stage)

We optionally **rerank** the vector-search results with a **cross-encoder** (e.g. `BAAI/bge-reranker-base`): we fetch more candidates (e.g. 20), score each (query, chunk) pair with the reranker, then return the top‑k by that score. This often improves precision at the cost of extra latency. Config: `RETRIEVAL_RERANK_ENABLED`, `RETRIEVAL_RERANK_MODEL`, `RETRIEVAL_RERANK_CANDIDATES`. Set `RETRIEVAL_RERANK_ENABLED=false` to disable.
