FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv

WORKDIR /app

# Install uv
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv

# Copy workspace manifests first for layer caching
COPY pyproject.toml /app/pyproject.toml
COPY apps/api/pyproject.toml /app/apps/api/pyproject.toml
COPY packages/core/pyproject.toml /app/packages/core/pyproject.toml

# Copy source
COPY apps/api /app/apps/api
COPY packages/core /app/packages/core
COPY packages/agents /app/packages/agents

# Resolve and install
RUN uv sync --package swarm-api --frozen --no-dev || uv sync --package swarm-api --no-dev

ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000

CMD ["uvicorn", "swarm_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
