"""Runtime configuration, read from environment variables (and an optional .env file)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


@dataclass(frozen=True)
class Settings:
    # LLM (any OpenAI-compatible endpoint: Groq, OpenAI, Ollama, vLLM, ...)
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    # Vector store: QDRANT_URL empty -> embedded Qdrant Local stored in QDRANT_PATH
    qdrant_url: str
    qdrant_api_key: str
    qdrant_path: str
    collection: str
    # Where embeddings are computed: "client" (FastEmbed, local CPU) or "server" (Qdrant inference)
    inference: str
    dense_model: str
    dense_dim: int
    sparse_model: str
    bm25_language: str
    # Observability (optional)
    langfuse_public_key: str
    langfuse_secret_key: str
    langfuse_base_url: str

    @property
    def uses_local_qdrant(self) -> bool:
        return not self.qdrant_url

    @property
    def tracing_enabled(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)

    @classmethod
    def from_env(cls, env_file: str | Path | None = ".env") -> "Settings":
        if env_file and Path(env_file).exists():
            load_dotenv(env_file, override=False)
        qdrant_url = _env("QDRANT_URL")
        inference = _env("EMBEDDING_INFERENCE") or ("server" if qdrant_url else "client")
        if inference not in {"client", "server"}:
            raise ValueError("EMBEDDING_INFERENCE must be 'client' or 'server'")
        if not (_env("LANGFUSE_PUBLIC_KEY") and _env("LANGFUSE_SECRET_KEY")):
            # Langfuse is optional: without credentials, turn its @observe exporter into a no-op.
            os.environ.setdefault("LANGFUSE_TRACING_ENABLED", "false")
        return cls(
            llm_base_url=_env("LLM_BASE_URL", "https://api.groq.com/openai/v1"),
            llm_api_key=_env("LLM_API_KEY"),
            llm_model=_env("LLM_MODEL", "openai/gpt-oss-20b"),
            qdrant_url=qdrant_url,
            qdrant_api_key=_env("QDRANT_API_KEY"),
            qdrant_path=_env("QDRANT_PATH", ".qdrant"),
            collection=_env("QDRANT_COLLECTION", "knowledge_base"),
            inference=inference,
            dense_model=_env("DENSE_MODEL", "intfloat/multilingual-e5-small"),
            dense_dim=int(_env("DENSE_DIM", "384")),
            sparse_model=_env("SPARSE_MODEL", "qdrant/bm25"),
            bm25_language=_env("BM25_LANGUAGE", "french"),
            langfuse_public_key=_env("LANGFUSE_PUBLIC_KEY"),
            langfuse_secret_key=_env("LANGFUSE_SECRET_KEY"),
            langfuse_base_url=_env("LANGFUSE_BASE_URL", "https://cloud.langfuse.com"),
        )
