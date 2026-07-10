from argparse import Namespace
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tjsp_scraper.cli import validate_scrape_args
from tjsp_scraper.db import connect, init_db, upsert_documents
from tjsp_scraper.models import Document
from tjsp_scraper.scraper import parse_br_date, parse_total_results


class DatabaseTests(unittest.TestCase):
    def test_upsert_without_full_text_preserves_existing_text(self) -> None:
        with TemporaryDirectory() as directory:
            with connect(Path(directory) / "test.duckdb") as connection:
                init_db(connection)
                upsert_documents(
                    connection, [Document(id="doc-1", full_text="stored body")]
                )
                upsert_documents(
                    connection,
                    [Document(id="doc-1", full_text=None, summary="new summary")],
                )
                row = connection.execute(
                    "SELECT full_text, summary FROM documents WHERE id = 'doc-1'"
                ).fetchone()

        self.assertEqual(row, ("stored body", "new summary"))

    def test_upsert_replaces_full_text_when_new_text_is_available(self) -> None:
        with TemporaryDirectory() as directory:
            with connect(Path(directory) / "test.duckdb") as connection:
                init_db(connection)
                upsert_documents(connection, [Document(id="doc-1", full_text="old")])
                upsert_documents(connection, [Document(id="doc-1", full_text="new")])
                row = connection.execute(
                    "SELECT full_text FROM documents WHERE id = 'doc-1'"
                ).fetchone()

        self.assertIsNotNone(row)
        assert row is not None
        self.assertEqual(row[0], "new")


class ParsingTests(unittest.TestCase):
    def test_total_result_input_accepts_thousands_separator(self) -> None:
        html = '<input id="hdnTotalResultado" value="1.000">'
        self.assertEqual(parse_total_results(html), 1000)

    def test_invalid_calendar_date_is_ignored(self) -> None:
        self.assertIsNone(parse_br_date("31/02/2026"))

    def test_valid_date_is_parsed_from_label_text(self) -> None:
        self.assertEqual(parse_br_date("Publicado em 10/07/2026"), date(2026, 7, 10))


class CliValidationTests(unittest.TestCase):
    def base_args(self, **overrides: object) -> Namespace:
        values = {
            "max_pages": 1,
            "timeout": 30.0,
            "retries": 3,
            "retry_sleep": 1.0,
            "document_types": "1,2",
            "origins": "3,4,5",
            "decision_start": "",
            "decision_end": "",
            "publication_start": "",
            "publication_end": "",
        }
        values.update(overrides)
        return Namespace(**values)

    def test_empty_document_types_are_rejected(self) -> None:
        with self.assertRaisesRegex(SystemExit, "document-types"):
            validate_scrape_args(self.base_args(document_types=","))

    def test_invalid_direct_date_is_rejected(self) -> None:
        with self.assertRaisesRegex(SystemExit, "Invalid date"):
            validate_scrape_args(self.base_args(decision_start="2026-99-99"))


if __name__ == "__main__":
    unittest.main()
