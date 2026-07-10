from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict

from .models import SearchParams

DateField = Literal["decision", "publication"]


class BatchPlan(BaseModel):
    model_config = ConfigDict(frozen=True)

    params: SearchParams

    @property
    def type_label(self) -> str:
        return ",".join(self.params.document_types)

    @property
    def origin_label(self) -> str:
        return ",".join(self.params.origins)

    @property
    def date_label(self) -> str:
        if self.params.decision_start or self.params.decision_end:
            return (
                f"decision={self.params.decision_start or '..'}.."
                f"{self.params.decision_end or '..'}"
            )
        if self.params.publication_start or self.params.publication_end:
            return (
                f"publication={self.params.publication_start or '..'}.."
                f"{self.params.publication_end or '..'}"
            )
        return "date=all"


class BatchPlanner(BaseModel):
    """Builds small TJSP query buckets from high-level scrape options."""

    model_config = ConfigDict(frozen=True)

    params: SearchParams
    split_document_types: bool
    split_origins: bool
    date_field: DateField | None
    date_start: str
    date_end: str
    date_chunk_days: int

    def build(self) -> list[BatchPlan]:
        self._validate()

        batches = []
        for document_types in self._document_type_batches():
            for origins in self._origin_batches():
                for date_range in self._date_ranges():
                    params = self.params.model_copy(
                        update={"document_types": document_types, "origins": origins}
                    )
                    params = self._apply_date_range(params, date_range)
                    batches.append(BatchPlan(params=params))
        return batches

    def _validate(self) -> None:
        if self.date_chunk_days < 1:
            raise SystemExit("--date-chunk-days must be >= 1")
        if (self.date_start or self.date_end or self.date_field) and not (
            self.date_start and self.date_end and self.date_field
        ):
            raise SystemExit(
                "--date-field, --date-start, and --date-end must be used together"
            )

    def _document_type_batches(self) -> list[tuple[str, ...]]:
        if len(self.params.document_types) > 1 and self.split_document_types:
            return [(document_type,) for document_type in self.params.document_types]
        return [self.params.document_types]

    def _origin_batches(self) -> list[tuple[str, ...]]:
        if len(self.params.origins) > 1 and self.split_origins:
            return [(origin,) for origin in self.params.origins]
        return [self.params.origins]

    def _date_ranges(self) -> list[tuple[str, str] | None]:
        if not (self.date_start and self.date_end and self.date_field):
            return [None]
        return [
            (format_br_date(start), format_br_date(end))
            for start, end in iter_date_chunks(
                parse_cli_date(self.date_start),
                parse_cli_date(self.date_end),
                self.date_chunk_days,
            )
        ]

    def _apply_date_range(
        self, params: SearchParams, date_range: tuple[str, str] | None
    ) -> SearchParams:
        if date_range and self.date_field == "decision":
            return params.model_copy(
                update={
                    "decision_start": date_range[0],
                    "decision_end": date_range[1],
                    "publication_start": "",
                    "publication_end": "",
                }
            )
        if date_range and self.date_field == "publication":
            return params.model_copy(
                update={
                    "decision_start": "",
                    "decision_end": "",
                    "publication_start": date_range[0],
                    "publication_end": date_range[1],
                }
            )
        return params


def iter_date_chunks(start: date, end: date, chunk_days: int) -> list[tuple[date, date]]:
    if end < start:
        raise SystemExit("--date-end must be on or after --date-start")

    chunks = []
    current = start
    step = timedelta(days=chunk_days - 1)
    while current <= end:
        chunk_end = min(current + step, end)
        chunks.append((current, chunk_end))
        current = chunk_end + timedelta(days=1)
    return chunks


def parse_cli_date(value: str) -> date:
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    raise SystemExit(f"Invalid date {value!r}; use dd/mm/yyyy or yyyy-mm-dd")


def format_br_date(value: date) -> str:
    return value.strftime("%d/%m/%Y")
