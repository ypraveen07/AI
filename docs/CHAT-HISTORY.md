# Chat history and server-side memory

## Where is history stored?

**Conversation history is stored on the server** per **thread** using LangGraph’s **checkpointer** (`InMemorySaver`). For each request you send a **thread_id** (or omit it and the server generates one and returns it). All messages for that thread are loaded from the checkpointer, the new user message is appended (via the **add_messages** reducer), the graph runs (normalize → retrieve → generate), and the assistant reply is appended and saved. So:

- **Where:** In the **server’s in-memory checkpointer**, keyed by **thread_id**. There is no database persistence; the process’s memory holds the threads. For production you could switch to a persistent checkpointer (e.g. Postgres).
- **Persistence:** As long as you use the same **thread_id** in subsequent requests, the backend has full memory of that conversation. If you omit **thread_id**, each request gets a new thread and no prior history.

---

## How do you continue a conversation?

- **First request:** Send `POST /v1/chat` with `messages: [{ "role": "user", "content": "What is this PDF about?" }]`. Do not send `thread_id` (or send `null`). The response includes **`thread_id`** (e.g. a UUID). Save it on the client.
- **Next requests:** Send the **same** `thread_id` in the body (`thread_id: "uuid-from-first-response"`) or in the **X-Thread-ID** header. Send only the **new** user message in `messages`, e.g. `messages: [{ "role": "user", "content": "Are both independent?" }]`. The server loads the previous turns for that thread, appends your new message, runs RAG + query rewrite, and appends the assistant reply to the thread.

You can still send multiple messages in `messages` (e.g. for compatibility); the server uses only the **last user message** as the new turn and appends it to the thread’s history in the checkpointer.

---

## How many previous messages are used?

Controlled by **`CHAT_HISTORY_MAX_MESSAGES`** (config / env). Default: **10**.

- The checkpointer stores the **full** thread (all user and assistant messages). When building the prompt for **query rewrite** and **answer**, we use only the **last** `CHAT_HISTORY_MAX_MESSAGES` from that stored list.
- So: history is **stored** in full per thread; we **use** only the last N messages for rewrite and context to avoid huge prompts.

---

## Flow in one sentence

The client sends a **thread_id** (or gets one in the response) and the **latest user message**. The server loads that thread’s messages from the checkpointer, appends the new user message (reducer), runs normalize → retrieve → generate, appends the assistant reply to the thread, and returns the answer plus the same **thread_id** so the client can continue the conversation.
