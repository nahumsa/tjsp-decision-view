"""Document persistence operations."""

from .db import connect, init_db, upsert_documents

__all__ = ["connect", "init_db", "upsert_documents"]
