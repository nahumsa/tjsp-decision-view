from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class ParsedDocument(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    document_type: str | None
    process_number: str | None
    judging_body: str | None
    decision_text: str | None
    summary: str | None


class ParserResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    total_results: int
    documents: list[ParsedDocument]
