from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol

from .models import Document, ResultPage, SearchParams


class ScrapeClient(Protocol):
    def iter_pages(
        self, params: SearchParams, max_pages: int | None, fail_on_cap: bool = False
    ) -> Iterable[ResultPage]: ...

    def parse_documents(
        self, html: str, query: str, page_number: int, total_results: int
    ) -> Iterable[Document]: ...

    def fetch_full_text(self, url: str) -> str: ...

    def close(self) -> None: ...


class DocumentStore(Protocol):
    def upsert(self, documents: Iterable[Document]) -> None: ...

    def rebuild_search_index(self) -> None: ...
