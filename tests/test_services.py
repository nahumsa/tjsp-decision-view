from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tjsp_llm_extractor.repository import init_extraction_db
from tjsp_llm_extractor.schemas import ExtractedValue, ExtractionField
from tjsp_llm_extractor.service import (
    ExtractionRequest,
    ExtractionService,
)
from tjsp_scraper.models import Document
from tjsp_scraper.repository import connect, init_db, upsert_documents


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
                summary = ExtractionService(connection).extract(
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
                summary = ExtractionService(connection).extract(
                    self.request(),
                    [ExtractionField(name="outcome", description="Result")],
                    FakeExtractor,
                )
                row = connection.execute(
                    'SELECT outcome, outcome_analysis_ready FROM llm_extractions'
                ).fetchone()

        self.assertEqual((summary.documents, summary.values), (1, 1))
        self.assertEqual(row, ("procedente", True))


if __name__ == "__main__":
    unittest.main()
