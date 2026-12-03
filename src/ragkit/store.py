"""Qdrant-backed hybrid index (dense + BM25 sparse), identical for Local, Server and Cloud."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from qdrant_client import QdrantClient, models

from ragkit.config import Settings
from ragkit.documents import Chunk
from ragkit.encoders import Encoder, make_encoder

DENSE, SPARSE = "dense", "bm25"
SearchMode = Literal["dense", "sparse", "hybrid"]


@dataclass(frozen=True)
class Hit:
    text: str
    source: str
    score: float
    payload: dict


def make_client(settings: Settings) -> QdrantClient:
    if settings.uses_local_qdrant:
        return QdrantClient(path=settings.qdrant_path)
    return QdrantClient(
        url=settings.qdrant_url,
        api_key=settings.qdrant_api_key or None,
        cloud_inference=settings.inference == "server",
        timeout=60,
    )


class VectorStore:
    def __init__(self, settings: Settings, client: QdrantClient | None = None, encoder: Encoder | None = None):
        self.s = settings
        self.client = client or make_client(settings)
        self.encoder = encoder or make_encoder(settings)
        self.collection = settings.collection

    def ensure_collection(self, recreate: bool = False) -> None:
        exists = self.client.collection_exists(self.collection)
        if exists and recreate:
            self.client.delete_collection(self.collection)
            exists = False
        if not exists:
            self.client.create_collection(
                self.collection,
                vectors_config={DENSE: models.VectorParams(size=self.s.dense_dim, distance=models.Distance.COSINE)},
                sparse_vectors_config={SPARSE: models.SparseVectorParams(modifier=models.Modifier.IDF)},
            )

    def upsert(self, chunks: list[Chunk], batch_size: int = 32) -> int:
        for start in range(0, len(chunks), batch_size):
            batch = chunks[start : start + batch_size]
            texts = [c.text for c in batch]
            dense = self.encoder.dense(texts, "passage")
            sparse = self.encoder.sparse(texts, "passage")
            points = [
                models.PointStruct(id=c.id, vector={DENSE: d, SPARSE: sp}, payload=c.payload())
                for c, d, sp in zip(batch, dense, sparse)
            ]
            self.client.upsert(self.collection, points=points, wait=True)
        return len(chunks)

    def count(self) -> int:
        return self.client.count(self.collection, exact=True).count

    def search(self, query: str, k: int = 5, mode: SearchMode = "hybrid") -> list[Hit]:
        dense_q = self.encoder.dense([query], "query")[0] if mode != "sparse" else None
        sparse_q = self.encoder.sparse([query], "query")[0] if mode != "dense" else None
        if mode == "dense":
            result = self.client.query_points(self.collection, query=dense_q, using=DENSE, limit=k, with_payload=True)
        elif mode == "sparse":
            result = self.client.query_points(self.collection, query=sparse_q, using=SPARSE, limit=k, with_payload=True)
        else:
            result = self.client.query_points(
                self.collection,
                prefetch=[
                    models.Prefetch(query=dense_q, using=DENSE, limit=k * 4),
                    models.Prefetch(query=sparse_q, using=SPARSE, limit=k * 4),
                ],
                query=models.FusionQuery(fusion=models.Fusion.RRF),
                limit=k,
                with_payload=True,
            )
        return [
            Hit(text=p.payload["text"], source=p.payload.get("source", "?"), score=p.score, payload=p.payload)
            for p in result.points
        ]
