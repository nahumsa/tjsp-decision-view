# tjsp-scraper

Small Python/uv scraper for TJSP eproc jurisprudence:

`https://eproc1g.tjsp.jus.br/eproc/externo_controlador.php?acao=jurisprudencia@jurisprudencia/listar_resultados`

It stores result metadata, visible card text, optional inteiro-teor HTML text, and a DuckDB FTS index. Runtime dependencies are `requests`, `selectolax`, `duckdb`, `pydantic`, and the OpenAI Python SDK.

## Architecture

The application is organized around dependency-inverted services:

- `tjsp_scraper.service.ScrapeService` orchestrates batches through the narrow
  `ScrapeClient` and `DocumentStore` protocols. `TJSPClient` and
  `DuckDBDocumentStore` are replaceable infrastructure adapters.
- `tjsp_llm_extractor.service.ExtractionService` depends on the
  `ValueExtractor` and `ExtractionRepository` protocols. OpenAI and DuckDB are
  wired in only by the CLI composition root.
- Parsing, planning, schemas, quantitative normalization, validation, and
  benchmark implementations remain separate domain responsibilities.
- Services emit typed progress events; CLI modules own presentation and
  concrete resource lifecycles.

New providers or storage backends should implement the relevant protocol
instead of adding provider-specific branches to the services.

## Install

```bash
uv sync
```

## Scrape

By default this requests both target document types:

- `1`: acordao
- `2`: decisao monocratica

```bash
uv run tjsp-scraper scrape --query "indenizacao" --max-pages 2 --db data/tjsp.duckdb
```

When more than one document type is requested, the scraper queries each type separately by default. This prevents early pages sorted by TJSP from containing only one class. Use `--combined-document-types` if you want TJSP's mixed ordering instead.

Useful options:

```bash
uv run tjsp-scraper scrape \
  --query "plano de saude" \
  --document-types 1,2 \
  --origins 3,4,5 \
  --page-size 100 \
  --max-pages 5 \
  --db data/tjsp.duckdb
```

Use `--no-full-text` to avoid fetching each individual inteiro-teor HTML page.

## Date range backfills

For complete time ranges, use chunked date mode with `--all-pages`. The scraper splits each document type and date chunk into separate TJSP queries so broad ranges do not silently stop on the first sorted result class.

```bash
uv run tjsp-scraper scrape \
  --query "indenizacao" \
  --date-field publication \
  --date-start 2026-06-01 \
  --date-end 2026-06-30 \
  --date-chunk-days 1 \
  --all-pages \
  --db data/tjsp_june.duckdb
```

Use `--date-field decision` to filter by julgamento/decisao date instead. One-day chunks are safest because TJSP only exposes up to 1000 results for a single query bucket.

## Search the DuckDB FTS index

```bash
uv run tjsp-scraper search --db data/tjsp.duckdb "dano moral"
```

The underlying table is `documents`; the FTS index is recreated after each scrape with DuckDB's `fts` extension.

## Web frontend

A separate React/Vite search interface lives in [`frontend/`](frontend/). It is deployed independently and connects to an HTTP API through `VITE_API_URL`; see [`frontend/README.md`](frontend/README.md) for setup and the expected API contract.

## Search API

The independent read-only FastAPI service in [`backend/`](backend/) exposes the DuckDB FTS index to the frontend. See [`backend/README.md`](backend/README.md) for configuration and endpoints. Scraping, API serving, and the web interface can be run and deployed separately.

## Docker Compose

Choose the DuckDB file from `data/` and start the API and web interface:

```bash
cp .env.example .env
# Edit TJSP_DB_FILE if needed, then:
docker compose up --build
```

Open `http://localhost:8080`. Nginx serves the frontend and proxies `/api` to FastAPI, so the API is not exposed directly on the host.

The scraper is an opt-in tool profile and writes to the mounted `data/` directory:

```bash
docker compose --profile tools run --rm scraper \
  scrape --query "indenizacao" --max-pages 2 --db data/tjsp.duckdb
```

Stop the application with `docker compose down`.

## Extract values with OpenAI

The LLM extractor lives in the separate `tjsp_llm_extractor` package and runs as its own command. After scraping, send stored document text to OpenAI and write normalized values into DuckDB:

```bash
export OPENAI_API_KEY="..."

uv run tjsp-llm-extractor \
  --db data/tjsp.duckdb \
  --model "gpt-4.1-mini" \
  --limit 25
```

For an OpenAI-compatible provider, pass its API base URL and model:

```bash
uv run tjsp-llm-extractor \
  --db data/tjsp.duckdb \
  --api-key "$PROVIDER_API_KEY" \
  --base-url "https://provider.example.com/v1" \
  --model "provider-model-name"
```

You can also set `OPENAI_BASE_URL` instead of passing `--base-url`.
If the provider does not support the OpenAI Responses API, use chat-completions mode:

```bash
uv run tjsp-llm-extractor \
  --db data/tjsp.duckdb \
  --api-key "$PROVIDER_API_KEY" \
  --base-url "https://provider.example.com/v1" \
  --model "provider-model-name" \
  --api-mode chat
```

Extracted rows are stored in `llm_extractions`, keyed by document, extraction name, and model. Each extracted field is written as columns on the document row: `<field>`, `<field>_normalized`, `<field>_evidence`, `<field>_confidence`, and `<field>_notes`. By default the command extracts common legal and monetary fields such as judgment outcome, awarded value, moral damages, fees, interest, and monetary correction.

The extractor also writes guardrail columns for each field:

- `<field>_evidence_matches_source`: whether the evidence text can be found in the scraped document.
- `<field>_normalized_valid`: whether the normalized value is valid for the field type.
- `<field>_numeric_value`: parsed numeric value for quantitative fields when exactly one safe value is available.
- `<field>_numeric_unit`: `BRL` or `percent` for parsed quantitative fields.
- `<field>_analysis_ready`: conservative flag for downstream analysis. Quantitative fields require a value, confidence >= `0.8`, exact usable evidence, valid normalization, and one parsed numeric value.
- `<field>_validation_notes`: why a field was excluded from analysis.

Backfill or refresh guardrail columns for existing rows without making LLM calls:

```bash
uv run tjsp-llm-extractor \
  --db data/tjsp.duckdb \
  --model "gpt-4.1-mini" \
  --validate-existing \
  --limit 1000
```

While running, the extractor prints progress lines with the current document number, percentage, request/save status, document id, and cumulative extracted values.

Customize the fields with repeated `--field name:description` arguments:

```bash
uv run tjsp-llm-extractor \
  --db data/tjsp.duckdb \
  --model "gpt-4.1-mini" \
  --field "insurance_policy_limit:Limite da apolice de seguro mencionado na decisao" \
  --field "settlement_value:Valor de acordo homologado, se houver"
```

Generate only the concise decision summaries used by the web result cards:

```bash
uv run tjsp-llm-extractor \
  --db data/tjsp.duckdb \
  --model "gpt-4.1-mini" \
  --extraction-name "decision_summaries_v1" \
  --field "decision_summary:Resumo claro e autossuficiente da decisão em português brasileiro, em 2 a 3 frases. Identifique a controvérsia, o fundamento determinante e o resultado, sem inventar informações." \
  --limit 100
```

The API automatically uses the newest non-empty `decision_summary` for each document. Until one exists, the frontend formats the original TJSP summary into readable sentence case and removes common ementa section headings.

With Docker Compose, run it against the same mounted database through the opt-in extractor service:

```bash
OPENAI_API_KEY="..." docker compose --profile tools run --rm extractor \
  --db data/tjsp_jurisprudencia.duckdb \
  --model "gpt-4.1-mini" \
  --extraction-name "decision_summaries_v1" \
  --field "decision_summary:Resuma a controvérsia, o fundamento determinante e o resultado em 2 a 3 frases." \
  --limit 100
```

Useful options:

- `--model`: required LLM model name.
- `--api-key`: provider API key. Defaults to `OPENAI_API_KEY`.
- `--base-url`: OpenAI-compatible API base URL. Defaults to `OPENAI_BASE_URL`.
- `--api-mode`: `responses` by default; use `chat` for providers without Responses API support.
- `--extraction-name`: logical run name stored with rows. Defaults to `legal_values_v1`.
- `--where`: SQL predicate applied to `documents`, for example `document_type = 'Acórdão'`.
- `--include-existing`: re-run documents that already have extracted rows for the same extraction/model.
- `--validate-existing`: do not call the LLM; recompute guardrail columns for existing extraction rows.
- `--max-input-chars`: cap document text sent to OpenAI per row.
- `--max-retries`: retries for each LLM extraction after request or response parsing failure. Defaults to `3`.
- `--retry-delay-seconds`: seconds to wait between retry attempts. Defaults to `2`.

## Benchmarks

Benchmarks live in the `tjsp_scraper.benchmarks` submodule and reuse scraper constants, request setup, and `SearchParams`. Parser-specific dependencies are optional and installed with the `benchmarks` extra. It compares:

- `selectolax`
- `lxml`
- `beautifulsoup4`
- `beautifulsoup4_lxml`
- `pyquery`

Fetch one live TJSP page, save it, and benchmark parsing:

```bash
uv run --extra benchmarks tjsp-parser-benchmarks \
  --query "indenizacao" \
  --document-types 2 \
  --page-size 10 \
  --iterations 20 \
  --save-html /tmp/tjsp_benchmark_page.html
```

Repeat parser-only timing from the saved page:

```bash
uv run --extra benchmarks tjsp-parser-benchmarks \
  --html /tmp/tjsp_benchmark_page.html \
  --iterations 50
```

Run a subset:

```bash
uv run --extra benchmarks tjsp-parser-benchmarks \
  --html /tmp/tjsp_benchmark_page.html \
  --parsers selectolax,lxml,beautifulsoup4_lxml \
  --iterations 50
```
