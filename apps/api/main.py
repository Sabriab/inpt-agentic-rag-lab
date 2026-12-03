"""HTTP API exposing the RAG pipeline.

Run locally:  uv run uvicorn apps.api.main:app --reload
Production:   uvicorn apps.api.main:app --host 0.0.0.0 --port ${PORT:-8000}
"""

from __future__ import annotations

import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, Field

from ragkit.config import Settings
from ragkit.rag import RAGPipeline


def _read_kb(path: str, key: str) -> int | None:
    try:
        for line in Path(path).read_text().splitlines():
            if line.startswith(key):
                return int(line.split()[1])
    except OSError:
        pass
    return None


def memory_usage() -> dict:
    """Process RSS (current and peak) and, when available, the container cgroup usage/limit."""
    info = {"rss_mb": None, "peak_rss_mb": None, "cgroup_current_mb": None, "cgroup_limit_mb": None}
    rss, hwm = _read_kb("/proc/self/status", "VmRSS:"), _read_kb("/proc/self/status", "VmHWM:")
    info["rss_mb"] = round(rss / 1024, 1) if rss else None
    info["peak_rss_mb"] = round(hwm / 1024, 1) if hwm else None
    cg = Path("/sys/fs/cgroup")
    try:
        info["cgroup_current_mb"] = round(int((cg / "memory.current").read_text()) / 2**20, 1)
        limit = (cg / "memory.max").read_text().strip()
        info["cgroup_limit_mb"] = None if limit == "max" else round(int(limit) / 2**20, 1)
    except (OSError, ValueError):
        pass
    return info


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not hasattr(app.state, "pipeline"):  # tests may inject a pipeline beforehand
        app.state.settings = Settings.from_env()
        app.state.pipeline = RAGPipeline(app.state.settings)
    yield
    if app.state.settings.tracing_enabled:
        from langfuse import get_client

        get_client().flush()


app = FastAPI(title="ragkit API", version="0.1.0", lifespan=lifespan)


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """Optional shared-secret guard: enabled only when the API_KEY variable is set."""
    expected = os.environ.get("API_KEY", "")
    if expected and not (x_api_key and secrets.compare_digest(x_api_key, expected)):
        raise HTTPException(status_code=401, detail="invalid or missing X-API-Key header")


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    k: int = Field(default=4, ge=1, le=20)
    mode: Literal["hybrid", "dense", "sparse"] = "hybrid"


@app.get("/health")
def health(request: Request) -> dict:
    s: Settings = request.app.state.settings
    return {
        "status": "ok",
        "vector_store": "local" if s.uses_local_qdrant else "remote",
        "embedding_inference": s.inference,
        "llm_model": s.llm_model,
        "tracing": s.tracing_enabled,
        "memory": memory_usage(),
    }


@app.post("/search", dependencies=[Depends(require_api_key)])
def search(req: SearchRequest, request: Request) -> dict:
    hits = request.app.state.pipeline.retrieve(req.query, req.k, req.mode)
    return {"hits": [{"rank": i, "source": h.source, "score": round(h.score, 4), "text": h.text}
                     for i, h in enumerate(hits, 1)]}


@app.post("/ask", dependencies=[Depends(require_api_key)])
def ask(req: SearchRequest, request: Request) -> dict:
    return request.app.state.pipeline.answer(req.query, k=req.k, mode=req.mode).to_dict()
