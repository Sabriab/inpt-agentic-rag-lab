"""Ask a question to the RAG pipeline from the command line.

Usage: uv run python scripts/ask.py "question" [--mode hybrid|dense|sparse] [-k 5]
"""

import argparse
import json

from langfuse import get_client

from ragkit.config import Settings
from ragkit.rag import RAGPipeline


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--mode", default="hybrid", choices=["hybrid", "dense", "sparse"])
    parser.add_argument("-k", type=int, default=4)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    settings = Settings.from_env()
    result = RAGPipeline(settings).answer(args.question, k=args.k, mode=args.mode)
    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(result.answer, "\n")
        for s in result.sources:
            print(f"  [{s['rank']}] {s['source']} (score={s['score']})")
        print(f"\ntimings_ms={result.timings_ms} usage={result.usage}")
    if settings.tracing_enabled:
        get_client().flush()  # short-lived process: send buffered traces before exiting


if __name__ == "__main__":
    main()
