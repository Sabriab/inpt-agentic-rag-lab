"""Ingest a directory of text/markdown files into the configured Qdrant collection.

Usage: uv run python scripts/ingest.py [DATA_DIR] [--recreate]
"""

import argparse
import time

from ragkit.config import Settings
from ragkit.documents import build_chunks
from ragkit.store import VectorStore


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("data_dir", nargs="?", default="data/sample")
    parser.add_argument("--recreate", action="store_true", help="drop and recreate the collection")
    parser.add_argument("--max-chars", type=int, default=800)
    args = parser.parse_args()

    settings = Settings.from_env()
    target = settings.qdrant_path if settings.uses_local_qdrant else "Qdrant Cloud/Server"
    print(f"store={target} collection={settings.collection} inference={settings.inference}")

    chunks = build_chunks(args.data_dir, max_chars=args.max_chars)
    store = VectorStore(settings)
    store.ensure_collection(recreate=args.recreate)
    t0 = time.perf_counter()
    store.upsert(chunks)
    print(f"indexed {len(chunks)} chunks in {time.perf_counter() - t0:.1f}s; collection size={store.count()}")


if __name__ == "__main__":
    main()
