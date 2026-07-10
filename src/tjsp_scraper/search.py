"""DuckDB full-text indexing and search operations."""

from .db import rebuild_fts, search_documents

__all__ = ["rebuild_fts", "search_documents"]
