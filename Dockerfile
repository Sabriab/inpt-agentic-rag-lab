# API image. Default: remote retrieval (Qdrant Cloud) + remote LLM -> no embedding model inside,
# small memory footprint (fits 512 MB hosts). Build with EXTRAS="--extra api --extra local" to embed
# locally with FastEmbed (needed with a self-hosted Qdrant Server, which has no dense inference).
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_CACHE=1 PYTHONUNBUFFERED=1
ARG EXTRAS="--extra api"

WORKDIR /app
# 1) dependencies only (cached layer while the lock file is unchanged)
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev $EXTRAS --no-install-project
# 2) application code
COPY src ./src
COPY apps ./apps
COPY scripts ./scripts
RUN uv sync --locked --no-dev $EXTRAS

# Non-root user; /app/var is the only writable place (embedded Qdrant fallback, model cache).
RUN useradd --create-home app && mkdir -p /app/var/models && chown -R app /app/var
USER app
ENV PATH="/app/.venv/bin:$PATH" PORT=8000 \
    QDRANT_PATH=/app/var/qdrant FASTEMBED_CACHE_PATH=/app/var/models
EXPOSE 8000
CMD ["sh", "-c", "uvicorn apps.api.main:app --host 0.0.0.0 --port ${PORT}"]
