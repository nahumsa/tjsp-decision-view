"""Extraction persistence and selection operations."""

from .db import (
    ensure_extraction_columns,
    fetch_documents_for_extraction,
    fetch_extraction_rows_for_validation,
    init_extraction_db,
    upsert_extraction_row,
)

__all__ = [
    "ensure_extraction_columns",
    "fetch_documents_for_extraction",
    "fetch_extraction_rows_for_validation",
    "init_extraction_db",
    "upsert_extraction_row",
]
