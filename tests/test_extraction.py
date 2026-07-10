import math
import unittest

from tjsp_llm_extractor.quantitative import (
    parse_money_numbers,
    parse_percent_numbers,
)
from tjsp_llm_extractor.schemas import ExtractedValue


class ExtractionValidationTests(unittest.TestCase):
    def test_non_finite_confidence_is_not_analysis_grade(self) -> None:
        for confidence in (math.nan, math.inf, -math.inf):
            with self.subTest(confidence=confidence):
                value = ExtractedValue(
                    field_name="awarded_value",
                    field_value="R$ 100,00",
                    normalized_value="100.00",
                    evidence="R$ 100,00",
                    confidence=confidence,
                    notes=None,
                )
                self.assertEqual(value.confidence, 0.0)

    def test_brazilian_money_and_decimal_normalization_are_parsed(self) -> None:
        self.assertEqual(parse_money_numbers("R$ 7.500,00"), [7500.0])
        self.assertEqual(parse_money_numbers("7500.00"), [7500.0])

    def test_percent_parser_does_not_capture_case_numbers(self) -> None:
        self.assertEqual(parse_percent_numbers("processo 12345; juros de 10%"), [10.0])


if __name__ == "__main__":
    unittest.main()
