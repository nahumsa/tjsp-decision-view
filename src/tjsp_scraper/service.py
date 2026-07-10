from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .interfaces import DocumentStore, ScrapeClient
from .models import SearchParams
from .planning import BatchPlanner, DateField


@dataclass(frozen=True)
class ScrapeRequest:
    params: SearchParams
    max_pages: int | None
    fetch_full_text: bool = True
    fail_on_cap: bool = False
    split_document_types: bool = True
    split_origins: bool = False
    date_field: DateField | None = None
    date_start: str = ""
    date_end: str = ""
    date_chunk_days: int = 1


@dataclass(frozen=True)
class ScrapeSummary:
    parsed_documents: int
    unique_documents: int
    batches: int


@dataclass(frozen=True)
class ScrapeProgress:
    document_types: str
    origins: str
    date_range: str
    page: int
    parsed_documents: int
    total_results: int


class ScrapeService:
    def __init__(
        self,
        client: ScrapeClient,
        store: DocumentStore,
        progress: Callable[[ScrapeProgress], None] | None = None,
    ) -> None:
        self.client = client
        self.store = store
        self.progress = progress or (lambda _: None)

    def run(self, request: ScrapeRequest) -> ScrapeSummary:
        planner = BatchPlanner(
            params=request.params,
            split_document_types=request.split_document_types,
            split_origins=request.split_origins,
            date_field=request.date_field,
            date_start=request.date_start,
            date_end=request.date_end,
            date_chunk_days=request.date_chunk_days,
        )
        batches = planner.build()
        total_parsed = 0
        seen_ids: set[str] = set()

        for batch in batches:
            params = batch.params
            for page in self.client.iter_pages(
                params,
                max_pages=request.max_pages,
                fail_on_cap=request.fail_on_cap,
            ):
                documents = list(
                    self.client.parse_documents(
                        page.html,
                        params.query,
                        page.number,
                        page.total_results,
                    )
                )
                if request.fetch_full_text:
                    for document in documents:
                        if document.full_text_url:
                            document.full_text = self.client.fetch_full_text(
                                document.full_text_url
                            )
                self.store.upsert(documents)
                total_parsed += len(documents)
                seen_ids.update(document.id for document in documents)
                self.progress(
                    ScrapeProgress(
                        document_types=batch.type_label,
                        origins=batch.origin_label,
                        date_range=batch.date_label,
                        page=page.number,
                        parsed_documents=len(documents),
                        total_results=page.total_results,
                    )
                )
        self.store.rebuild_search_index()

        return ScrapeSummary(total_parsed, len(seen_ids), len(batches))
