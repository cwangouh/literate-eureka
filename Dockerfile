FROM ghcr.io/astral-sh/uv:0.13.15 AS uv
FROM python:3.12.3-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ENV PATH="/app/.venv/bin:$PATH"
COPY --from=uv /uv /uvx /usr/local/bin/
COPY pyproject.toml uv.lock ./
COPY app ./app
RUN UV_HTTP_TIMEOUT=180 UV_CONCURRENT_DOWNLOADS=3 \
    uv sync --locked --extra dev --no-cache --no-python-downloads
COPY alembic.ini ./
COPY alembic ./alembic

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
