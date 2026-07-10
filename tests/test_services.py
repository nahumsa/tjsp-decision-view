from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tjsp_llm_extractor.repository import DuckDBExtractionRepository, init_extraction_db
from tjsp_llm_extractor.schemas import ExtractedValue, ExtractionField
from tjsp_llm_extractor.service import (
    ExtractionRequest,
    ExtractionService,
)
from tjsp_scraper.models import Document
from tjsp_scraper.models import ResultPage, SearchParams
from tjsp_scraper.repository import connect, init_db, upsert_documents
from tjsp_scraper.service import ScrapeRequest, ScrapeService


class FakeScrapeClient:
    def __init__(self) -> None:
        self.closed = False

    def iter_pages(self, params, max_pages, fail_on_cap=False):
        yield ResultPage(number=1, html="fixture", total_results=1)

    def parse_documents(self, html, query, page_number, total_results):
        return [Document(id="doc-1", full_text_url="https://example.test/document")]

    def fetch_full_text(self, url):
        return "downloaded body"

    def close(self):
        self.closed = True


class FakeDocumentStore:
    def __init__(self) -> None:
        self.documents = []
        self.index_rebuilt = False

    def upsert(self, documents):
        self.documents.extend(documents)

    def rebuild_search_index(self):
        self.index_rebuilt = True


class FakeExtractor:
    def extract(self, document, fields):
        return [
            ExtractedValue(
                field_name=fields[0].name,
                field_value="procedente",
                normalized_value="procedente",
                evidence="procedente",
                confidence=0.9,
                notes=None,
            )
        ]


class ExtractionServiceTests(unittest.TestCase):
    def request(self) -> ExtractionRequest:
        return ExtractionRequest(
            extraction_name="test", model="fake-model", limit=10
        )

    def test_empty_selection_does_not_construct_provider_client(self) -> None:
        with TemporaryDirectory() as directory:
            with connect(Path(directory) / "test.duckdb") as connection:
                init_db(connection)
                init_extraction_db(connection)
                summary = ExtractionService(DuckDBExtractionRepository(connection)).extract(
                    self.request(),
                    [ExtractionField(name="outcome", description="Result")],
                    lambda: self.fail("provider client should not be constructed"),
                )

        self.assertEqual((summary.documents, summary.values), (0, 0))

    def test_extracted_values_are_persisted(self) -> None:
        with TemporaryDirectory() as directory:
            with connect(Path(directory) / "test.duckdb") as connection:
                init_db(connection)
                init_extraction_db(connection)
                upsert_documents(
                    connection,
                    [Document(id="doc-1", summary="pedido procedente")],
                )
                summary = ExtractionService(DuckDBExtractionRepository(connection)).extract(
                    self.request(),
                    [ExtractionField(name="outcome", description="Result")],
                    FakeExtractor,
                )
                row = connection.execute(
                    'SELECT outcome, outcome_analysis_ready FROM llm_extractions'
                ).fetchone()

        self.assertEqual((summary.documents, summary.values), (1, 1))
        self.assertEqual(row, ("procedente", True))


class ScrapeServiceTests(unittest.TestCase):
    def test_service_orchestrates_protocol_implementations(self) -> None:
        client = FakeScrapeClient()
        store = FakeDocumentStore()

        summary = ScrapeService(client, store).run(
            ScrapeRequest(
                params=SearchParams(), max_pages=1, split_document_types=False
            )
        )

        self.assertEqual((summary.parsed_documents, summary.unique_documents), (1, 1))
        self.assertEqual(store.documents[0].full_text, "downloaded body")
        self.assertTrue(store.index_rebuilt)
        self.assertFalse(client.closed)


if __name__ == "__main__":
    unittest.main()
