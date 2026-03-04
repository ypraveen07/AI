# Step 2 — What we're developing and why

This document explains **exactly what** we're building in Step 2, **why** each part exists, and **what breaks** if we skip it. Use it to understand the code and to explain the project in interviews.

---

## What we're developing (one sentence)

We're building the **ingestion pipeline**: the path from “a raw document (file or URL)” to “searchable chunks stored in the database with vectors.” This is the **knowledge base** that RAG will later search over.

---

## Why we need this step at all

- **RAG** = **R**etrieve + **G**enerate. The agent will *retrieve* relevant pieces of your documents and then *generate* an answer from them.
- To retrieve, we need something to search. That “something” is an **index of chunks** (pieces of text) with **vectors** (embeddings) so we can do semantic search.
- **Ingestion** = “turn documents into that index.” So ingestion is the **foundation of RAG**. Without it, the chat agent would have nothing to read from your docs.

**In short:** Step 2 builds the knowledge base. Step 3 (retrieval) will query it. Step 4 (LangGraph) will use retrieval + LLM to answer.

---

## The pipeline (five stages)

We implement one stage after another. Each stage has a clear job.

### 1. Upload

**What we're doing:**  
Provide a way to get a document into the system. We do this via an API: **POST /v1/ingest** with a **file upload** (e.g. a PDF or a .txt file). Later we can add “ingest from URL” or “ingest from GitHub.”

**Why:**  
We need a single, clear entry point. Everything else (parse, chunk, embed, store) works on “the document we just received.” Without a defined upload step, we’d have no standard way to add new docs.

**What breaks if we skip it:**  
No way to add documents except manual DB inserts or ad‑hoc scripts. Not production-ready and not testable via API.

---

### 2. Parse

**What we're doing:**  
Take the uploaded file and **extract plain text** from it. For `.txt` and `.md` we just read the file. For PDF we use a library (e.g. PyPDF2 or pypdf) to get text out of each page. We keep parsers in a dedicated module so we can add Word, HTML, etc. later.

**Why:**  
Chunking and embedding need **text**. PDF/HTML are not “just text”—they have layout and structure. Parsing gives us a consistent text representation so the rest of the pipeline is format-agnostic.

**What breaks if we skip it:**  
We’d try to chunk or embed binary or structured data. Retrieval would return garbage or fail. Proper parsing is what makes “any document type” possible.

---

### 3. Chunk

**What we're doing:**  
Split the long parsed text into **smaller pieces (chunks)**. We use:
- a **maximum chunk size** (e.g. 512 characters or ~128 tokens) so each piece fits in context,
- a **small overlap** (e.g. 50 characters) so we don’t cut sentences in the middle and we keep a bit of context across boundaries.

**Why:**  
We don’t want to retrieve “the whole 100-page PDF.” We want “the two paragraphs that answer the user’s question.” Chunking gives us **granular retrieval**. Overlap helps avoid losing meaning at chunk edges.

**What breaks if we skip it:**  
We’d store whole documents as one blob. Retrieval would return huge, noisy context; the LLM would waste tokens and answer quality would drop. Chunking is why RAG is precise.

---

### 4. Embed

**What we're doing:**  
Turn each chunk’s text into a **vector (embedding)** using a **local model** (sentence-transformers, e.g. `all-MiniLM-L6-v2`). So we get one vector per chunk (e.g. 384 numbers). No API calls—everything runs on your machine.

**Why:**  
Semantic search = “find chunks whose *meaning* is similar to the question.” Embeddings encode meaning into vectors. Similar meaning → similar vectors. So we can later “search by vector” (nearest neighbor) instead of only keyword match.

**What breaks if we skip it:**  
We’d only have keyword search. No “understand the question and find the right passage.” RAG quality would be much weaker. Embeddings are what make retrieval “smart.”

---

### 5. Store

**What we're doing:**  
Save each chunk and its embedding in **Postgres** using the **pgvector** extension. So we have a table with: document id, chunk index, chunk text, embedding vector, and optional metadata (e.g. source filename, page). This table is what the retriever (Step 3) will query.

**Why:**  
We need a **persistent, queryable index**. Postgres + pgvector gives us:
- ACID and backups,
- vector similarity search (e.g. “top 10 chunks closest to this query vector”),
- filters (e.g. by document or source) for later ACLs and multi-tenancy.

**What breaks if we skip it:**  
We’d have no durable index. We’d recompute embeddings every time or keep everything in memory—not scalable and not production-ready. Store is what makes the knowledge base real and reusable.

---

## End-to-end flow (what actually runs)

1. User uploads a file → **Upload**
2. Backend reads file → **Parse** (text/md or PDF → one string)
3. That string → **Chunk** (list of short strings)
4. Each chunk → **Embed** (list of vectors)
5. Chunks + vectors + metadata → **Store** (insert into Postgres)
6. API returns e.g. `{ "document_id": "...", "chunks_stored": 12 }`

Later, when the user asks a question, we’ll **embed the question**, search the **store** for the nearest chunks, and pass those chunks to the LLM. That’s Step 3 + Step 4; Step 2 is only “fill the store.”

---

## Summary for interviews

- **What:** Ingestion pipeline = Upload → Parse → Chunk → Embed → Store. We’re building the **knowledge base** for RAG.
- **Why:** RAG needs something to retrieve from; that something is a vector index of chunks. Ingestion builds that index from raw documents.
- **What if we skip:** No index → RAG can’t retrieve → no grounded answers. Bad chunking or no embeddings → bad retrieval quality. No store → no persistent, scalable knowledge base.

When we implement, we’ll do it in this order: DB schema → Parse → Chunk → Embed → Store → API, so you can follow along and see how each piece fits.
