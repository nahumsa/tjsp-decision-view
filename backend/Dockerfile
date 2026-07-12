FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev
RUN uv run python -c "import duckdb; connection = duckdb.connect(); connection.execute('INSTALL fts'); connection.close()"

ENV PATH="/app/.venv/bin:$PATH"

EXPOSE 8000
CMD ["tjsp-search-api"]
