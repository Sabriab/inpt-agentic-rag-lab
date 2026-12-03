from pathlib import Path

import pytest

from ragkit.documents import build_chunks, chunk_text
from ragkit.rag import RAGPipeline

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample"


def test_chunk_text_respects_max_size_and_keeps_all_content():
    paragraphs = [f"Paragraphe {i} " + "mot " * 40 for i in range(10)]
    chunks = chunk_text("\n\n".join(paragraphs), max_chars=500, overlap=50)
    assert len(chunks) > 1
    assert all(len(c) <= 500 for c in chunks)
    for i in range(10):
        assert any(f"Paragraphe {i} " in c for c in chunks)


def test_chunk_ids_are_deterministic():
    first = [c.id for c in build_chunks(SAMPLE)]
    second = [c.id for c in build_chunks(SAMPLE)]
    assert first == second and len(set(first)) == len(first)


@pytest.mark.parametrize("mode", ["dense", "sparse", "hybrid"])
def test_search_returns_relevant_document(store, mode):
    store.upsert(build_chunks(SAMPLE))
    hits = store.search("AC-55 compressor oil separator", k=3, mode=mode)
    # Sparse search only returns documents sharing at least one term with the query.
    assert 1 <= len(hits) <= 3
    assert "compressor-ac55-datasheet.md" in [h.source for h in hits]


def test_reingest_is_idempotent(store):
    chunks = build_chunks(SAMPLE)
    store.upsert(chunks)
    store.upsert(chunks)
    assert store.count() == len(chunks)


class FakeLLM:
    """Minimal stand-in for the OpenAI client: records the prompt and returns a canned answer."""

    def __init__(self):
        self.messages = None
        self.chat = self
        self.completions = self

    def create(self, model, messages, **kwargs):
        from types import SimpleNamespace as NS

        self.messages = messages
        return NS(choices=[NS(message=NS(content="Réponse [1]"))], usage=None)


def test_pipeline_grounds_prompt_in_retrieved_passages(settings, store):
    store.upsert(build_chunks(SAMPLE))
    llm = FakeLLM()
    result = RAGPipeline(settings, store=store, llm=llm).answer("code E-07 pompe", k=2)
    prompt = llm.messages[-1]["content"]
    assert "[1] (source:" in prompt and "code E-07 pompe" in prompt
    assert len(result.sources) == 2 and result.answer == "Réponse [1]"
