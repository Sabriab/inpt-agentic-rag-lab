"""Document loading and chunking (deliberately simple; later sessions replace it)."""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path

TEXT_SUFFIXES = {".md", ".txt"}


@dataclass(frozen=True)
class Chunk:
    text: str
    source: str
    index: int
    metadata: dict = field(default_factory=dict)

    @property
    def id(self) -> str:
        # Deterministic id: re-ingesting the same chunk overwrites it instead of duplicating it.
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{self.source}#{self.index}"))

    def payload(self) -> dict:
        return {"text": self.text, "source": self.source, "chunk_index": self.index, **self.metadata}


def load_texts(directory: str | Path) -> list[tuple[str, str]]:
    """Return (relative path, content) for every text/markdown file under ``directory``."""
    root = Path(directory)
    files = sorted(p for p in root.rglob("*") if p.suffix.lower() in TEXT_SUFFIXES)
    return [(p.relative_to(root).as_posix(), p.read_text(encoding="utf-8")) for p in files]


def chunk_text(text: str, max_chars: int = 800, overlap: int = 100) -> list[str]:
    """Greedy paragraph packing; paragraphs longer than ``max_chars`` are split on sentences."""
    if overlap >= max_chars:
        raise ValueError("overlap must be smaller than max_chars")
    pieces: list[str] = []
    for para in (p.strip() for p in re.split(r"\n\s*\n", text)):
        if not para:
            continue
        if len(para) <= max_chars:
            pieces.append(para)
            continue
        sentences = re.split(r"(?<=[.!?])\s+", para)
        buf = ""
        for s in sentences:
            if buf and len(buf) + len(s) + 1 > max_chars:
                pieces.append(buf)
                buf = buf[-overlap:] + " " + s if overlap else s
            else:
                buf = f"{buf} {s}".strip()
        if buf:
            pieces.append(buf)

    chunks: list[str] = []
    current = ""
    for piece in pieces:
        if current and len(current) + len(piece) + 2 > max_chars:
            chunks.append(current)
            current = piece
        else:
            current = f"{current}\n\n{piece}".strip()
    if current:
        chunks.append(current)
    return chunks


def build_chunks(directory: str | Path, max_chars: int = 800, overlap: int = 100) -> list[Chunk]:
    return [
        Chunk(text=t, source=source, index=i)
        for source, content in load_texts(directory)
        for i, t in enumerate(chunk_text(content, max_chars, overlap))
    ]
