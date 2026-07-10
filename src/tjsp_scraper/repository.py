"""Document persistence operations and DuckDB adapter."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import duckdb

from .db import connect, init_db, upsert_documents
from .models import Document
from .search import rebuild_fts


class DuckDBDocumentStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.connection: duckdb.DuckDBPyConnection | None = None

    def __enter__(self) -> DuckDBDocumentStore:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = connect(self.path)
        init_db(self.connection)
        return self

    def __exit__(self, *_: object) -> None:
        if self.connection is not None:
            self.connection.close()
            self.connection = None

    def upsert(self, documents: Iterable[Document]) -> None:
        upsert_documents(self._connection(), documents)

    def rebuild_search_index(self) -> None:
        rebuild_fts(self._connection())

    def _connection(self) -> duckdb.DuckDBPyConnection:
        if self.connection is None:
            raise RuntimeError("Document store is not open")
        return self.connection


__all__ = ["DuckDBDocumentStore", "connect", "init_db", "upsert_documents"]
