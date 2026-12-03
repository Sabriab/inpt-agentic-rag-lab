"""OpenAI-compatible chat client (Groq by default), with optional Langfuse instrumentation."""

from __future__ import annotations

from ragkit.config import Settings


def make_llm_client(settings: Settings):
    if not settings.llm_api_key:
        raise RuntimeError("LLM_API_KEY is not set")
    if settings.tracing_enabled:
        # Drop-in replacement that records every call (prompt, output, tokens, latency) in Langfuse.
        from langfuse.openai import OpenAI
    else:
        from openai import OpenAI
    return OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key, max_retries=2, timeout=60)
