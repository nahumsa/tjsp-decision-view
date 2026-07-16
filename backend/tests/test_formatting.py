from __future__ import annotations

from pathlib import Path
import unittest

from tjsp_api.formatting import format_legal_document


FIXTURES = Path(__file__).parent / "fixtures" / "full_texts"


class FormatLegalDocumentTests(unittest.TestCase):
    def test_certificate_references_do_not_create_extra_acordao_sections(self) -> None:
        for fixture in FIXTURES.glob("*.txt"):
            with self.subTest(fixture=fixture.name):
                full_text = fixture.read_text(encoding="utf-8")

                sections = format_legal_document(full_text)["sections"]

                self.assertEqual(
                    [section["title"] for section in sections], ["ACÓRDÃO"]
                )


if __name__ == "__main__":
    unittest.main()
