from __future__ import annotations

import argparse
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from tjsp_scraper.constants import (
    DEFAULT_DOCUMENT_TYPES,
    DEFAULT_ORIGINS,
    DEFAULT_PAGE_SIZE,
    DEFAULT_RETRIES,
    DEFAULT_RETRY_SLEEP_SECONDS,
    DEFAULT_TIMEOUT_SECONDS,
)
from tjsp_scraper.models import SearchParams
from tjsp_scraper.scraper import TJSPClient

from .models import ParserResult
from .parsers import build_parser as build_result_parser
from .parsers import parser_names


DEFAULT_QUERY = "indenização"


def main() -> None:
    cli_parser = build_cli_parser()
    args = cli_parser.parse_args()
    validate_args(cli_parser, args)

    if args.html:
        html = Path(args.html).read_text(encoding=args.encoding)
        fetch_seconds = None
    else:
        client = TJSPClient(
            timeout=args.timeout, retries=args.retries, retry_sleep=args.retry_sleep
        )
        params = SearchParams(
            query=args.query,
            origins=split_csv(args.origins),
            document_types=split_csv(args.document_types),
            page_size=args.page_size,
        )
        try:
            started = perf_counter()
            page = next(iter(client.iter_pages(params, max_pages=1)))
            fetch_seconds = perf_counter() - started
            html = page.html
        finally:
            client.close()
        if args.save_html:
            output_path = Path(args.save_html)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(html, encoding=args.encoding)

    selected_parser_names = (
        parser_names() if args.parsers == "all" else tuple(split_csv(args.parsers))
    )
    validate_equivalent_results(selected_parser_names, html)
    for parser_name in selected_parser_names:
        benchmark_parser(parser_name, html, args.iterations, args.warmup, args.encoding)

    print(f"html_bytes={len(html.encode(args.encoding, errors='replace'))}")
    if fetch_seconds is not None:
        print(f"fetch_seconds={fetch_seconds:.6f}")


def benchmark_parser(
    parser_name: str, html: str, iterations: int, warmup: int, encoding: str
) -> None:
    parser = build_result_parser(parser_name)
    parse_times = []
    result = None

    for _ in range(warmup):
        result = parser.parse(html)

    for _ in range(iterations):
        started = perf_counter()
        result = parser.parse(html)
        parse_times.append(perf_counter() - started)

    assert result is not None
    print(
        "\t".join(
            [
                f"parser={parser_name}",
                f"total_results={result.total_results}",
                f"documents={len(result.documents)}",
                f"iterations={iterations}",
                f"mean_ms={mean(parse_times) * 1000:.3f}",
                f"median_ms={median(parse_times) * 1000:.3f}",
                f"min_ms={min(parse_times) * 1000:.3f}",
                f"max_ms={max(parse_times) * 1000:.3f}",
            ]
        )
    )


def validate_equivalent_results(names: tuple[str, ...], html: str) -> None:
    baseline_name = names[0]
    baseline = build_result_parser(baseline_name).parse(html)
    for name in names[1:]:
        result = build_result_parser(name).parse(html)
        if comparable_result(result) != comparable_result(baseline):
            raise RuntimeError(
                f"Parser output mismatch: {name!r} differs from {baseline_name!r}"
            )


def comparable_result(result: ParserResult) -> tuple[object, ...]:
    return (
        result.total_results,
        tuple(document.model_dump() for document in result.documents),
    )


def validate_args(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    if args.iterations < 1:
        parser.error("--iterations must be >= 1")
    if args.warmup < 0:
        parser.error("--warmup must be >= 0")
    if args.timeout <= 0:
        parser.error("--timeout must be > 0")
    if args.retries < 1:
        parser.error("--retries must be >= 1")
    if args.retry_sleep < 0:
        parser.error("--retry-sleep must be >= 0")

    selected = parser_names() if args.parsers == "all" else split_csv(args.parsers)
    if not selected:
        parser.error("--parsers must contain at least one parser")
    unknown = sorted(set(selected).difference(parser_names()))
    if unknown:
        parser.error(f"unknown parser(s): {', '.join(unknown)}")
    if not args.html:
        if not split_csv(args.document_types):
            parser.error("--document-types must contain at least one value")
        if not split_csv(args.origins):
            parser.error("--origins must contain at least one value")


def build_cli_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tjsp-parser-benchmarks",
        description="Benchmark multiple HTML parsers on one TJSP result page.",
    )
    parser.add_argument(
        "--html",
        default="",
        help="Parse an existing HTML file instead of fetching a live page.",
    )
    parser.add_argument(
        "--save-html",
        default="",
        help="Save the fetched live page to this path before benchmarking parse time.",
    )
    parser.add_argument("--encoding", default="utf-8", help="Encoding for HTML files")
    parser.add_argument("--query", default=DEFAULT_QUERY, help="TJSP search term")
    parser.add_argument(
        "--document-types",
        default=",".join(DEFAULT_DOCUMENT_TYPES),
        help="Comma-separated TJSP type IDs.",
    )
    parser.add_argument(
        "--origins",
        default=",".join(DEFAULT_ORIGINS),
        help="Comma-separated TJSP origin IDs.",
    )
    parser.add_argument(
        "--page-size",
        type=int,
        choices=(10, 25, 50, 100),
        default=DEFAULT_PAGE_SIZE,
        help="TJSP result page size to fetch.",
    )
    parser.add_argument(
        "--parsers",
        default="all",
        help=f"Comma-separated parsers or 'all'. Available: {', '.join(parser_names())}",
    )
    parser.add_argument(
        "--iterations", type=int, default=50, help="Timed parse iterations"
    )
    parser.add_argument("--warmup", type=int, default=5, help="Untimed warmup iterations")
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help="HTTP timeout in seconds",
    )
    parser.add_argument(
        "--retries", type=int, default=DEFAULT_RETRIES, help="HTTP attempts per request"
    )
    parser.add_argument(
        "--retry-sleep",
        type=float,
        default=DEFAULT_RETRY_SLEEP_SECONDS,
        help="Base retry sleep in seconds; multiplied by attempt number.",
    )
    return parser


def split_csv(value: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in value.split(",") if part.strip())
