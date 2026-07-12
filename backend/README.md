# TJSP Search API

Independent, read-only FastAPI service between the scraper's DuckDB database and the web frontend.

```bash
cd backend
uv sync
TJSP_DB_PATH=../data/tjsp.duckdb uv run tjsp-search-api
```

Interactive API documentation is available at `http://localhost:8000/docs`.

## Endpoints

- `GET /api/health` — database availability, document count, and last scrape time.
- `GET /api/search` — full-text search with `q`, `page`, `limit`, `document_type`, `date_from`, and `date_to`.
- `GET /api/documents/{id}` — complete stored document.

The service never writes to DuckDB. Point `TJSP_DB_PATH` at the database maintained by the scraper and configure browser origins with comma-separated `TJSP_CORS_ORIGINS`.
