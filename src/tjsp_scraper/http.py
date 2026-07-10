from __future__ import annotations

from collections.abc import Iterable
import time

import requests

from .constants import (
    ACCEPT_HEADER,
    ISO_8859_1,
    LIST_URL,
    PAGE_URL,
    TJSP_RESULT_CAP,
    USER_AGENT,
)
from .models import Document, ResultPage, SearchParams
from .parsing import html_to_text, parse_documents, parse_total_results


class TJSPClient:
    def __init__(
        self, timeout: float = 30.0, retries: int = 5, retry_sleep: float = 2.0
    ) -> None:
        self.timeout = timeout
        self.retries = retries
        self.retry_sleep = retry_sleep
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, "Accept": ACCEPT_HEADER})

    def iter_pages(
        self, params: SearchParams, max_pages: int | None, fail_on_cap: bool = False
    ) -> Iterable[ResultPage]:
        if max_pages is not None and max_pages < 1:
            return

        html = self._post(LIST_URL, params.payload(page=1))
        total_results = parse_total_results(html)
        if fail_on_cap and total_results > TJSP_RESULT_CAP:
            raise RuntimeError(
                f"TJSP reported {total_results} results for one query bucket; "
                f"split the query further because only {TJSP_RESULT_CAP} are exposed."
            )
        yield ResultPage(number=1, html=html, total_results=total_results)

        capped_results = (
            min(total_results, TJSP_RESULT_CAP) if total_results else params.page_size
        )
        available_pages = max(
            1, (capped_results + params.page_size - 1) // params.page_size
        )
        page_limit = (
            available_pages if max_pages is None else min(max_pages, available_pages)
        )
        for page_number in range(2, page_limit + 1):
            html = self._post(
                PAGE_URL, params.payload(page=page_number, total_results=total_results)
            )
            yield ResultPage(number=page_number, html=html, total_results=total_results)

    def parse_documents(
        self, html: str, query: str, page_number: int, total_results: int
    ) -> Iterable[Document]:
        return parse_documents(html, query, page_number, total_results)

    def fetch_full_text(self, url: str) -> str:
        response = self._request("get", url)
        response.encoding = response.encoding or ISO_8859_1
        return html_to_text(response.text)

    def close(self) -> None:
        self.session.close()

    def _post(self, url: str, data: list[tuple[str, str]]) -> str:
        response = self._request("post", url, data=data)
        response.encoding = response.encoding or ISO_8859_1
        return response.text

    def _request(
        self, method: str, url: str, data: list[tuple[str, str]] | None = None
    ) -> requests.Response:
        last_error: Exception | None = None
        attempts = max(1, self.retries)
        for attempt in range(1, attempts + 1):
            try:
                response = self.session.request(
                    method, url, timeout=self.timeout, data=data
                )
                response.raise_for_status()
                return response
            except requests.RequestException as exc:
                last_error = exc
                if attempt == attempts:
                    break
                time.sleep(self.retry_sleep * attempt)
        assert last_error is not None
        raise last_error
