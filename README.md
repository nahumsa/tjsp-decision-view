# TJSP Scraper

TJSP Scraper aims to provide better search and intelligence for decisions from
the Tribunal de Justiça de São Paulo (TJSP), making its jurisprudence easier to
find, understand, and analyze.

The project provides an end-to-end workflow for:

- scraping acórdãos and decisões monocráticas from TJSP;
- storing documents in DuckDB with full-text search;
- searching and reading decisions through a web interface;
- optionally extracting structured legal information and concise summaries with
  an OpenAI-compatible model.

## Quick start with Docker

Create the local configuration and collect documents into the shared database:

```bash
cp .env.example .env
docker compose --profile tools run --rm scraper \
  scrape --query "indenizacao" --max-pages 2 --db data/tjsp.duckdb
```

Start the search API and web interface:

```bash
docker compose up --build
```

Open [http://localhost:8080](http://localhost:8080).

## Command-line use

Install the Python project with [uv](https://docs.astral.sh/uv/):

```bash
uv sync
```

Scrape TJSP decisions:

```bash
uv run tjsp-scraper scrape \
  --query "plano de saude" \
  --max-pages 5 \
  --db data/tjsp.duckdb
```

Search the collected documents:

```bash
uv run tjsp-scraper search --db data/tjsp.duckdb "dano moral"
```

To enrich stored documents with an LLM, set `OPENAI_API_KEY` and run:

```bash
uv run tjsp-llm-extractor \
  --db data/tjsp.duckdb \
  --model "gpt-4.1-mini" \
  --limit 25
```

## Project components

- `src/tjsp_scraper`: scraper and command-line search tools.
- `src/tjsp_llm_extractor`: optional LLM-based document enrichment.
- [`backend/`](backend/README.md): read-only search API.
- [`frontend/`](frontend/README.md): browser-based search interface.

Each component can be run independently or together through Docker Compose.
