from argparse import Namespace
import unittest

from tjsp_scraper.benchmarks.cli import build_cli_parser, validate_args
from tjsp_scraper.benchmarks.parsers import (
    parse_total_results_regex,
    parser_names,
)


class BenchmarkTests(unittest.TestCase):
    def test_result_count_regex_accepts_attribute_order_and_single_quotes(self) -> None:
        html = "<input value='1.234' type='hidden' id='hdnTotalResultado'>"
        self.assertEqual(parse_total_results_regex(html), 1234)

    def test_zero_iterations_are_rejected(self) -> None:
        parser = build_cli_parser()
        args = Namespace(
            iterations=0,
            warmup=0,
            timeout=1.0,
            retries=1,
            retry_sleep=0.0,
            parsers="all",
            html="fixture.html",
            document_types="",
            origins="",
        )
        with self.assertRaises(SystemExit):
            validate_args(parser, args)

    def test_unknown_parser_is_rejected(self) -> None:
        parser = build_cli_parser()
        args = Namespace(
            iterations=1,
            warmup=0,
            timeout=1.0,
            retries=1,
            retry_sleep=0.0,
            parsers="missing",
            html="fixture.html",
            document_types="",
            origins="",
        )
        with self.assertRaises(SystemExit):
            validate_args(parser, args)

    def test_expected_parsers_are_registered(self) -> None:
        self.assertEqual(len(parser_names()), 5)


if __name__ == "__main__":
    unittest.main()
