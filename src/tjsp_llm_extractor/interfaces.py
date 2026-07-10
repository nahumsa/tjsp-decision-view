from __future__ import annotations

from typing import Protocol

from .schemas import ExtractedValue, ExtractionField


class ValueExtractor(Protocol):
    def extract(
        self, document: dict[str, object], fields: list[ExtractionField]
    ) -> list[ExtractedValue]: ...


class ExtractionRepository(Protocol):
    def fetch_documents(
        self,
        *,
        limit: int,
        extraction_name: str,
        model: str,
        missing_only: bool,
        where_sql: str,
    ) -> list[dict[str, object]]: ...

    def fetch_validation_rows(
        self, *, limit: int, extraction_name: str, model: str
    ) -> list[dict[str, object]]: ...

    def upsert(self, row: dict[str, object]) -> None: ...
