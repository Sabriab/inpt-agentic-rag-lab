"""Text encoders producing the inputs Qdrant expects for dense and sparse (BM25) vectors.

Two interchangeable strategies:

* ``ClientEncoder``: embeddings are computed in this process with FastEmbed (ONNX, CPU).
* ``ServerEncoder``: Qdrant computes embeddings itself (Qdrant Cloud Inference); we only
  send ``models.Document`` objects, so the application needs no ML runtime.

Both produce identical dense vectors for ``intfloat/multilingual-e5-small`` (verified:
cosine 1.000000), provided the E5 ``query:`` / ``passage:`` prefixes are applied
locally, because Qdrant Cloud adds them automatically.
"""

from __future__ import annotations

from functools import cached_property
from typing import Protocol

from qdrant_client import models

from ragkit.config import Settings

E5_PREFIXES = {"query": "query: ", "passage": "passage: "}


class Encoder(Protocol):
    def dense(self, texts: list[str], kind: str) -> list: ...

    def sparse(self, texts: list[str], kind: str) -> list: ...


class ServerEncoder:
    def __init__(self, settings: Settings):
        self.s = settings

    def dense(self, texts: list[str], kind: str) -> list[models.Document]:
        return [models.Document(text=t, model=self.s.dense_model) for t in texts]

    def sparse(self, texts: list[str], kind: str) -> list[models.Document]:
        options = {"language": self.s.bm25_language}
        return [models.Document(text=t, model=self.s.sparse_model, options=options) for t in texts]


class ClientEncoder:
    def __init__(self, settings: Settings):
        self.s = settings

    @cached_property
    def _dense_model(self):
        from fastembed import TextEmbedding
        from fastembed.common.model_description import ModelSource, PoolingType

        name = self.s.dense_model
        supported = {m["model"].lower() for m in TextEmbedding.list_supported_models()}
        if name.lower() not in supported and name == "intfloat/multilingual-e5-small":
            # Not bundled with FastEmbed: register the official ONNX export from Hugging Face.
            TextEmbedding.add_custom_model(
                model=name,
                pooling=PoolingType.MEAN,
                normalization=True,
                sources=ModelSource(hf=name),
                dim=384,
                model_file="onnx/model.onnx",
            )
        return TextEmbedding(name)

    @cached_property
    def _sparse_model(self):
        from fastembed import SparseTextEmbedding

        return SparseTextEmbedding("Qdrant/bm25", language=self.s.bm25_language)

    def dense(self, texts: list[str], kind: str) -> list[list[float]]:
        prefix = E5_PREFIXES[kind] if "e5" in self.s.dense_model.lower() else ""
        return [v.tolist() for v in self._dense_model.embed([prefix + t for t in texts])]

    def sparse(self, texts: list[str], kind: str) -> list[models.SparseVector]:
        embed = self._sparse_model.query_embed if kind == "query" else self._sparse_model.embed
        return [
            models.SparseVector(indices=e.indices.tolist(), values=e.values.tolist())
            for e in embed(texts)
        ]


def make_encoder(settings: Settings) -> Encoder:
    return ServerEncoder(settings) if settings.inference == "server" else ClientEncoder(settings)
