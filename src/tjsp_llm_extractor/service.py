from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .extraction import (
    document_from_validation_row,
    extracted_data_row,
    extracted_values_from_row,
)
from .interfaces import ExtractionRepository, ValueExtractor
from .schemas import ExtractionField


@dataclass(frozen=True)
class ExtractionRequest:
    extraction_name: str
    model: str
    limit: int
    include_existing: bool = False
    where_sql: str = ""


@dataclass(frozen=True)
class ExtractionSummary:
    documents: int
    values: int


@dataclass(frozen=True)
class ExtractionProgress:
    index: int
    total: int
    document_id: str
    status: str
    extracted_values: int


class ExtractionService:
    def __init__(
        self,
        repository: ExtractionRepository,
        progress: Callable[[ExtractionProgress], None] | None = None,
    ) -> None:
        self.repository = repository
        self.progress = progress or (lambda _: None)

    def extract(
        self,
        request: ExtractionRequest,
        fields: list[ExtractionField],
        extractor_factory: Callable[[], ValueExtractor],
    ) -> ExtractionSummary:
        documents = self.repository.fetch_documents(
            limit=request.limit,
            extraction_name=request.extraction_name,
            model=request.model,
            missing_only=not request.include_existing,
            where_sql=request.where_sql,
        )
        total_values = 0
        total_documents = len(documents)
        if not documents:
            return ExtractionSummary(0, 0)
        extractor = extractor_factory()
        for index, document in enumerate(documents, start=1):
            document_id = str(document["id"])
            self.progress(
                ExtractionProgress(
                    index, total_documents, document_id, "requesting", total_values
                )
            )
            values = extractor.extract(document, fields)
            self.repository.upsert(
                extracted_data_row(
                    document_id=document_id,
                    extraction_name=request.extraction_name,
                    model=request.model,
                    values=values,
                    document=document,
                )
            )
            total_values += len(values)
            self.progress(
                ExtractionProgress(
                    index, total_documents, document_id, "saved", total_values
                )
            )
        return ExtractionSummary(total_documents, total_values)

    def validate_existing(
        self, request: ExtractionRequest, fields: list[ExtractionField]
    ) -> ExtractionSummary:
        rows = self.repository.fetch_validation_rows(
            limit=request.limit,
            extraction_name=request.extraction_name,
            model=request.model,
        )
        total_values = 0
        for row in rows:
            values = extracted_values_from_row(fields, row)
            self.repository.upsert(
                extracted_data_row(
                    document_id=str(row["document_id"]),
                    extraction_name=str(row["extraction_name"]),
                    model=str(row["model"]),
                    values=values,
                    document=document_from_validation_row(row),
                )
            )
            total_values += len(values)
        return ExtractionSummary(len(rows), total_values)
