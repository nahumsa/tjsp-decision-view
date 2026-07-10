from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from .constants import (
    DEFAULT_DOCUMENT_TYPES,
    DEFAULT_FIELD,
    DEFAULT_ORDER,
    DEFAULT_ORIGINS,
    DEFAULT_PAGE_SIZE,
    LIST_URL,
)


class SearchParams(BaseModel):
    model_config = ConfigDict(frozen=True)

    query: str = ""
    origins: tuple[str, ...] = DEFAULT_ORIGINS
    document_types: tuple[str, ...] = DEFAULT_DOCUMENT_TYPES
    field: str = DEFAULT_FIELD
    page_size: int = DEFAULT_PAGE_SIZE
    order: str = DEFAULT_ORDER
    decision_start: str = ""
    decision_end: str = ""
    publication_start: str = ""
    publication_end: str = ""

    def payload(self, page: int, total_results: int | None = None) -> list[tuple[str, str]]:
        data = [
            ("txtPesquisa", self.query),
            ("rdoCampo", self.field),
            ("selTamanhoPagina", str(self.page_size)),
            ("selOrdenacao", self.order),
            ("hdnPaginaAtual", str(page)),
            ("dtDecisaoInicio", self.decision_start),
            ("dtDecisaoFim", self.decision_end),
            ("hdnDecisaoInicio", self.decision_start),
            ("hdnDecisaoFim", self.decision_end),
            ("dtPublicacaoInicio", self.publication_start),
            ("dtPublicacaoFim", self.publication_end),
            ("hdnPublicacaoInicio", self.publication_start),
            ("hdnPublicacaoFim", self.publication_end),
        ]
        for origin in self.origins:
            data.append(("selOrigem[]", origin))
        for document_type in self.document_types:
            data.append(("selTipoDocumento[]", document_type))
        if total_results is not None:
            total_pages = max(1, (total_results + self.page_size - 1) // self.page_size)
            data.append(("hdnTotalResultado", str(total_results)))
            data.append(("hdnTotalPaginas", str(total_pages)))
        return data


class ResultPage(BaseModel):
    model_config = ConfigDict(frozen=True)

    number: int
    html: str
    total_results: int


class Document(BaseModel):
    model_config = ConfigDict(validate_assignment=True)

    id: str
    document_type: str | None = None
    process_number: str | None = None
    case_class: str | None = None
    state: str | None = None
    judging_body: str | None = None
    decision_date: date | None = None
    publication_date: date | None = None
    judge: str | None = None
    decision_text: str | None = None
    summary: str | None = None
    citation: str | None = None
    full_text: str | None = None
    source_url: str = LIST_URL
    full_text_url: str | None = None
    process_url: str | None = None
    search_query: str = ""
    page_number: int = 1
    document_position: int | None = None
    total_results: int = Field(default=0, ge=0)

    def as_row(self) -> tuple[object, ...]:
        return (
            self.id,
            self.document_type,
            self.process_number,
            self.case_class,
            self.state,
            self.judging_body,
            self.decision_date,
            self.publication_date,
            self.judge,
            self.decision_text,
            self.summary,
            self.citation,
            self.full_text,
            self.source_url,
            self.full_text_url,
            self.process_url,
            self.search_query,
            self.page_number,
            self.document_position,
            self.total_results,
        )
