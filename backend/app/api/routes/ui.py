"""Tiny web UI for chatting with the agent."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()


@router.get("/ui", include_in_schema=False, response_class=HTMLResponse)
def ui_page() -> HTMLResponse:
    """Serve a minimal chat UI."""
    html = """
<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <title>CG Local RAG Chat</title>
    <style>
      body {
        margin: 0;
        font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        background: #0f172a;
        color: #e5e7eb;
        display: flex;
        flex-direction: column;
        height: 100vh;
      }
      header {
        padding: 0.75rem 1rem;
        background: #020617;
        border-bottom: 1px solid #1f2937;
        display: flex;
        align-items: center;
        justify-content: space-between;
      }
      header h1 {
        margin: 0;
        font-size: 1rem;
        font-weight: 600;
      }
      header span {
        font-size: 0.75rem;
        color: #9ca3af;
      }
      #chat {
        flex: 1;
        overflow-y: auto;
        padding: 1rem;
        display: flex;
        flex-direction: column;
        gap: 0.75rem;
      }
      .msg {
        max-width: 70%;
        padding: 0.6rem 0.75rem;
        border-radius: 0.75rem;
        font-size: 0.9rem;
        line-height: 1.4;
        white-space: pre-wrap;
      }
      .msg.user {
        align-self: flex-end;
        background: #2563eb;
      }
      .msg.assistant {
        align-self: flex-start;
        background: #111827;
        border: 1px solid #1f2937;
      }
      .citations {
        margin-top: 0.35rem;
        font-size: 0.75rem;
        color: #9ca3af;
      }
      #composer {
        padding: 0.75rem;
        border-top: 1px solid #1f2937;
        display: flex;
        gap: 0.5rem;
        background: #020617;
      }
      #input {
        flex: 1;
        resize: none;
        border-radius: 0.5rem;
        border: 1px solid #374151;
        padding: 0.5rem 0.6rem;
        background: #020617;
        color: #e5e7eb;
        font-size: 0.9rem;
        min-height: 2.5rem;
        max-height: 6rem;
      }
      #input:focus {
        outline: none;
        border-color: #3b82f6;
      }
      #send {
        padding: 0 1rem;
        border-radius: 0.5rem;
        border: none;
        background: #3b82f6;
        color: white;
        font-size: 0.9rem;
        font-weight: 500;
        cursor: pointer;
      }
      #send:disabled {
        opacity: 0.6;
        cursor: default;
      }
      #status {
        font-size: 0.75rem;
        color: #9ca3af;
        margin-left: 0.5rem;
      }
    </style>
  </head>
  <body>
    <header>
      <h1>CG Local RAG Chat</h1>
      <span id="header-thread"></span>
    </header>
    <main id="chat"></main>
    <div id="composer">
      <textarea id="input" placeholder="Ask a question about your docs..."></textarea>
      <button id="send">Send</button>
    </div>
    <script>
      const chatEl = document.getElementById("chat");
      const inputEl = document.getElementById("input");
      const sendEl = document.getElementById("send");
      const headerThreadEl = document.getElementById("header-thread");

      let threadId = window.localStorage.getItem("cg-thread-id") || "";

      function updateThreadHeader() {
        headerThreadEl.textContent = threadId ? `thread: ${threadId.slice(0, 8)}…` : "";
      }
      updateThreadHeader();

      function addMessage(role, content, citations) {
        const div = document.createElement("div");
        div.className = "msg " + role;
        div.textContent = content;
        if (role === "assistant" && Array.isArray(citations) && citations.length > 0) {
          const c = document.createElement("div");
          c.className = "citations";
          c.textContent = "Sources: " + citations.join(", ");
          div.appendChild(c);
        }
        chatEl.appendChild(div);
        chatEl.scrollTop = chatEl.scrollHeight;
      }

      async function sendMessage() {
        const text = inputEl.value.trim();
        if (!text) return;
        addMessage("user", text);
        inputEl.value = "";
        sendEl.disabled = true;

        const body = {
          messages: [{ role: "user", content: text }],
          stream: false,
          thread_id: threadId || null,
        };
        try {
          const res = await fetch("/v1/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
          });
          if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            addMessage("assistant", "Error: " + (err.detail || res.statusText));
          } else {
            const data = await res.json();
            threadId = data.thread_id || threadId;
            if (threadId) {
              window.localStorage.setItem("cg-thread-id", threadId);
            }
            updateThreadHeader();
            const msg = data.message || { content: "" };
            addMessage("assistant", msg.content || "", data.citations || []);
          }
        } catch (e) {
          addMessage("assistant", "Network error: " + e);
        } finally {
          sendEl.disabled = false;
          inputEl.focus();
        }
      }

      sendEl.addEventListener("click", sendMessage);
      inputEl.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
          e.preventDefault();
          sendMessage();
        }
      });
    </script>
  </body>
</html>
    """
    return HTMLResponse(content=html)

