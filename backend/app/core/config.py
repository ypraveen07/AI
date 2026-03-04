from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "local"
    log_level: str = "INFO"

    database_url: str = "postgresql://cg:cg@localhost:5433/cg"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b-instruct"

    # Ingestion (Step 2): chunk size/overlap in characters; embed model for sentence-transformers
    ingest_chunk_size: int = 512
    ingest_chunk_overlap: int = 50
    ingest_embed_model: str = "all-MiniLM-L6-v2"

    # Retrieval (Step 3): default number of chunks to return per query
    retrieval_top_k: int = 5

    # Reranking: optional second-stage cross-encoder to reorder candidates (better precision, more latency)
    retrieval_rerank_enabled: bool = True
    retrieval_rerank_model: str = "BAAI/bge-reranker-base"
    retrieval_rerank_candidates: int = (
        20  # fetch this many from vector search, then rerank and return top_k
    )

    # Chat history: how many recent messages to use for query rewrite + answer context (0 = no history)
    chat_history_max_messages: int = 10


@lru_cache
def get_settings() -> Settings:
    return Settings()
