from __future__ import annotations

from datetime import date
from time import perf_counter
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import Settings
from .formatting import format_legal_document
from .repository import DocumentRepository


settings = Settings.from_environment()
repository = DocumentRepository(settings.database_path)

app = FastAPI(
    title="TJSP Search API",
    description="Read-only API for full-text search over scraped TJSP documents.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.exception_handler(FileNotFoundError)
async def database_not_found(_: Request, error: FileNotFoundError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(error)})


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", **repository.health()}


@app.get("/api/search")
def search(
    q: str = Query(default="", max_length=500),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    document_type: str | None = Query(default=None, max_length=100),
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict[str, Any]:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from must not be after date_to")

    started = perf_counter()
    items, total = repository.search(
        q,
        page=page,
        limit=limit,
        document_type=document_type,
        date_from=date_from.isoformat() if date_from else None,
        date_to=date_to.isoformat() if date_to else None,
    )
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": limit,
        "query_time_ms": round((perf_counter() - started) * 1000, 1),
    }


@app.get("/api/documents/{document_id}")
def get_document(document_id: str) -> dict[str, Any]:
    document = repository.get(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    document.update(format_legal_document(
        document.get("full_text")
        or document.get("decision_text")
        or document.get("summary")
    ))
    document["insights"] = repository.get_insights(document_id)
    return document
