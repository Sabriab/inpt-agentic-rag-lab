"""Shared test fixtures: offline settings and a deterministic fake encoder (no network, no model)."""

from __future__ import annotations

import hashlib
import math
import os
import re

os.environ["LANGFUSE_TRACING_ENABLED"] = "false"  # tests never export traces

import pytest
from qdrant_client import QdrantClient, models

from ragkit.config import Settings
from ragkit.store import VectorStore

DIM = 256


def tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def bucket(token: str, size: int) -> int:
    return int(hashlib.md5(token.encode()).hexdigest(), 16) % size


class FakeEncoder:
    """Hashed bag-of-words: texts sharing words get similar vectors. Enough to test the plumbing."""

    def dense(self, texts, kind):
        out = []
        for t in texts:
            v = [0.0] * DIM
            for tok in tokens(t):
                v[bucket(tok, DIM)] += 1.0
            norm = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / norm for x in v])
        return out

    def sparse(self, texts, kind):
        out = []
        for t in texts:
            counts: dict[int, float] = {}
            for tok in tokens(t):
                idx = bucket(tok, 2**20)
                counts[idx] = counts.get(idx, 0.0) + 1.0
            out.append(models.SparseVector(indices=list(counts), values=list(counts.values())))
        return out


@pytest.fixture
def settings() -> Settings:
    return Settings(
        llm_base_url="http://llm.invalid/v1", llm_api_key="test", llm_model="test-model",
        qdrant_url="", qdrant_api_key="", qdrant_path=":memory:", collection="test_kb",
        inference="client", dense_model="fake", dense_dim=DIM, sparse_model="fake", bm25_language="french",
        langfuse_public_key="", langfuse_secret_key="", langfuse_base_url="",
    )


@pytest.fixture
def store(settings) -> VectorStore:
    vs = VectorStore(settings, client=QdrantClient(":memory:"), encoder=FakeEncoder())
    vs.ensure_collection(recreate=True)
    return vs
