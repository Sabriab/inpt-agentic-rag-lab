"""Retrieval-augmented generation: retrieve -> build grounded prompt -> generate."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field

from langfuse import observe

from ragkit.config import Settings
from ragkit.llm import make_llm_client
from ragkit.store import Hit, SearchMode, VectorStore

SYSTEM_PROMPT = """You are a technical knowledge assistant.
Answer ONLY from the numbered context passages. Cite passages like [1] or [2][3].
If the context does not contain the answer, say that you do not know.
Answer in the language of the question."""


@dataclass
class Answer:
    question: str
    answer: str
    sources: list[dict]
    timings_ms: dict = field(default_factory=dict)
    usage: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def build_prompt(question: str, hits: list[Hit]) -> str:
    context = "\n\n".join(f"[{i}] (source: {h.source})\n{h.text}" for i, h in enumerate(hits, 1))
    return f"Context:\n{context}\n\nQuestion: {question}"


class RAGPipeline:
    def __init__(self, settings: Settings, store: VectorStore | None = None, llm=None):
        self.s = settings
        self.store = store or VectorStore(settings)
        self.llm = llm or make_llm_client(settings)

    @observe(name="retrieve", as_type="retriever")
    def retrieve(self, question: str, k: int, mode: SearchMode) -> list[Hit]:
        return self.store.search(question, k=k, mode=mode)

    @observe(name="rag-answer")
    def answer(self, question: str, k: int = 5, mode: SearchMode = "hybrid") -> Answer:
        t0 = time.perf_counter()
        hits = self.retrieve(question, k, mode)
        t1 = time.perf_counter()
        response = self.llm.chat.completions.create(
            model=self.s.llm_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_prompt(question, hits)},
            ],
            temperature=0.1,
        )
        t2 = time.perf_counter()
        usage = response.usage.model_dump() if response.usage else {}
        return Answer(
            question=question,
            answer=response.choices[0].message.content or "",
            sources=[{"rank": i, "source": h.source, "score": round(h.score, 4), "text": h.text}
                     for i, h in enumerate(hits, 1)],
            timings_ms={"retrieval": round((t1 - t0) * 1000), "generation": round((t2 - t1) * 1000)},
            usage={k: usage.get(k) for k in ("prompt_tokens", "completion_tokens", "total_tokens")},
        )
