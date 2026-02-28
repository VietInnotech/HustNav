# HustNav Backend — Multi-stage Dockerfile
# Produces a slim Python image with FastAPI + uvicorn.

FROM python:3.12-slim AS base

WORKDIR /app

# Install system deps for psycopg and PostGIS bindings
RUN apt-get update && \
    apt-get install -y --no-install-recommends libpq-dev && \
    rm -rf /var/lib/apt/lists/*

# Install uv for fast dependency resolution
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Copy dependency specification
COPY pyproject.toml ./

# Install Python dependencies (no dev group)
RUN uv pip install --system --no-cache -r pyproject.toml

# Copy application code
COPY backend/ ./backend/
COPY scripts/ ./scripts/

# Set Python path so imports resolve
ENV PYTHONPATH=/app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

# Default: run public mode
ENV APP_MODE=public
ENV DATABASE_URL=postgresql://hustnav:hustnav@postgres:5432/hustnav

CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
