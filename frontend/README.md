# TJSP Search Web

Standalone React/Vite frontend for searching the scraped TJSP document corpus.

## Run

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Set `VITE_API_URL` to the backend API base URL. If the API is unavailable, the UI automatically displays a clearly labelled, in-memory demo dataset.

## API contract

### Search

`GET /api/search?q=dano+moral&page=1&limit=10&document_type=Acórdão&date_from=2024-01-01&date_to=2025-12-31`

The frontend accepts either a bare array (compatible with the current `search_documents` result) or a paginated response:

```json
{
  "items": [{
    "id": "document-id",
    "document_type": "Acórdão",
    "process_number": "0000000-00.0000.8.26.0000",
    "case_class": "Apelação Cível",
    "judging_body": "31ª Câmara de Direito Privado",
    "decision_date": "2025-04-29",
    "publication_date": "2025-05-05",
    "judge": "Nome do relator",
    "summary": "Ementa...",
    "llm_summary": "Resumo conciso gerado pelo extrator...",
    "snippet": "Trecho relevante...",
    "score": 8.72
  }],
  "total": 128,
  "page": 1,
  "page_size": 10,
  "query_time_ms": 18
}
```

### Document detail

`GET /api/documents/{id}` returns the fields above plus `full_text`, `decision_text`, `content_markdown`, `full_text_url`, `process_url`, and/or `source_url`. FastAPI derives `content_markdown` from the stored legal text; the frontend only renders it.

The backend should allow the frontend origin via CORS, or both can be placed behind one reverse proxy with `/api` routed to the backend.
