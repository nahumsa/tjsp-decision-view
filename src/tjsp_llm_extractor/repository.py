"""Extraction persistence and DuckDB repository adapter."""

from __future__ import annotations

import duckdb

from .db import (
    ensure_extraction_columns,
    fetch_documents_for_extraction,
    fetch_extraction_rows_for_validation,
    init_extraction_db,
    upsert_extraction_row,
)


class DuckDBExtractionRepository:
    def __init__(self, connection: duckdb.DuckDBPyConnection) -> None:
        self.connection = connection

    def fetch_documents(
        self,
        *,
        limit: int,
        extraction_name: str,
        model: str,
        missing_only: bool,
        where_sql: str,
    ) -> list[dict[str, object]]:
        return fetch_documents_for_extraction(
            self.connection,
            limit=limit,
            extraction_name=extraction_name,
            model=model,
            missing_only=missing_only,
            where_sql=where_sql,
        )

    def fetch_validation_rows(
        self, *, limit: int, extraction_name: str, model: str
    ) -> list[dict[str, object]]:
        return fetch_extraction_rows_for_validation(
            self.connection,
            limit=limit,
            extraction_name=extraction_name,
            model=model,
        )

    def upsert(self, row: dict[str, object]) -> None:
        upsert_extraction_row(self.connection, row)

__all__ = [
    "DuckDBExtractionRepository",
    "ensure_extraction_columns",
    "fetch_documents_for_extraction",
    "fetch_extraction_rows_for_validation",
    "init_extraction_db",
    "upsert_extraction_row",
]
