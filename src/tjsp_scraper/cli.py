from __future__ import annotations

import argparse
from pathlib import Path

from .constants import (
    DEFAULT_DATE_CHUNK_DAYS,
    DEFAULT_DB_PATH,
    DEFAULT_DOCUMENT_TYPES,
    DEFAULT_FIELD,
    DEFAULT_MAX_PAGES,
    DEFAULT_ORDER,
    DEFAULT_ORIGINS,
    DEFAULT_PAGE_SIZE,
    DEFAULT_RETRIES,
    DEFAULT_RETRY_SLEEP_SECONDS,
    DEFAULT_TIMEOUT_SECONDS,
    TJSP_RESULT_CAP,
)
from .repository import DuckDBDocumentStore, connect
from .search import search_documents
from .models import SearchParams
from .planning import parse_cli_date
from .http import TJSPClient
from .service import ScrapeProgress, ScrapeRequest, ScrapeService


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "search":
        run_search(args)
        return

    run_scrape(args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tjsp-scraper",
        description="Scrape TJSP eproc jurisprudence into a DuckDB database with FTS.",
    )
    subparsers = parser.add_subparsers(dest="command")
    parser.set_defaults(command="scrape")

    scrape = subparsers.add_parser("scrape", help="Scrape TJSP jurisprudence results")
    add_scrape_args(scrape)
    add_scrape_args(parser)

    search = subparsers.add_parser("search", help="Search an existing DuckDB FTS index")
    search.add_argument("term", help="Search term passed to DuckDB FTS")
    search.add_argument("--db", default=DEFAULT_DB_PATH, help="DuckDB file")
    search.add_argument("--limit", type=int, default=10, help="Maximum rows to print")

    return parser


def add_scrape_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--query", default="", help="TJSP search term")
    parser.add_argument("--db", default=DEFAULT_DB_PATH, help="DuckDB file")
    parser.add_argument(
        "--max-pages",
        type=int,
        default=DEFAULT_MAX_PAGES,
        help="Maximum result pages to fetch",
    )
    parser.add_argument(
        "--all-pages",
        action="store_true",
        help=(
            "Fetch every available page for each query bucket, "
            f"up to TJSP's {TJSP_RESULT_CAP}-result cap."
        ),
    )
    parser.add_argument(
        "--page-size",
        type=int,
        choices=(10, 25, 50, 100),
        default=DEFAULT_PAGE_SIZE,
        help="TJSP results per page",
    )
    parser.add_argument(
        "--document-types",
        default=",".join(DEFAULT_DOCUMENT_TYPES),
        help="Comma-separated TJSP type IDs. Defaults to 1,2 (acordao and decisao monocratica).",
    )
    parser.add_argument(
        "--combined-document-types",
        action="store_true",
        help="Query all requested document types together instead of paging each type separately.",
    )
    parser.add_argument(
        "--origins",
        default=",".join(DEFAULT_ORIGINS),
        help="Comma-separated TJSP origin IDs. Defaults to 3,4,5.",
    )
    parser.add_argument(
        "--split-origins",
        action="store_true",
        help="Query each requested origin separately. Useful when date/type buckets exceed 1000 results.",
    )
    parser.add_argument(
        "--field",
        choices=("I", "E"),
        default=DEFAULT_FIELD,
        help="Search in inteiro teor (I) or ementa (E).",
    )
    parser.add_argument(
        "--order",
        choices=("1", "2"),
        default=DEFAULT_ORDER,
        help="TJSP order: 1 newest, 2 oldest.",
    )
    parser.add_argument(
        "--decision-start", default="", help="Decision date start, dd/mm/yyyy"
    )
    parser.add_argument(
        "--decision-end", default="", help="Decision date end, dd/mm/yyyy"
    )
    parser.add_argument(
        "--publication-start", default="", help="Publication date start, dd/mm/yyyy"
    )
    parser.add_argument(
        "--publication-end", default="", help="Publication date end, dd/mm/yyyy"
    )
    parser.add_argument(
        "--date-field",
        choices=("decision", "publication"),
        default=None,
        help="Date field to chunk with --date-start/--date-end.",
    )
    parser.add_argument(
        "--date-start",
        default="",
        help="Start date for chunked range scraping, dd/mm/yyyy or yyyy-mm-dd.",
    )
    parser.add_argument(
        "--date-end",
        default="",
        help="End date for chunked range scraping, dd/mm/yyyy or yyyy-mm-dd.",
    )
    parser.add_argument(
        "--date-chunk-days",
        type=int,
        default=DEFAULT_DATE_CHUNK_DAYS,
        help="Days per chunk for --date-start/--date-end. Use 1 for safest complete backfills.",
    )
    parser.add_argument(
        "--no-full-text",
        action="store_true",
        help="Do not request each inteiro-teor HTML page; index card text only.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help="HTTP timeout in seconds",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=DEFAULT_RETRIES,
        help="HTTP attempts per request",
    )
    parser.add_argument(
        "--retry-sleep",
        type=float,
        default=DEFAULT_RETRY_SLEEP_SECONDS,
        help="Base retry sleep in seconds; multiplied by the attempt number.",
    )


def run_scrape(args: argparse.Namespace) -> None:
    validate_scrape_args(args)
    document_types = split_csv(args.document_types)
    params = SearchParams(
        query=args.query,
        origins=split_csv(args.origins),
        document_types=document_types,
        field=args.field,
        page_size=args.page_size,
        order=args.order,
        decision_start=args.decision_start,
        decision_end=args.decision_end,
        publication_start=args.publication_start,
        publication_end=args.publication_end,
    )

    db_path = Path(args.db)
    client = TJSPClient(
        timeout=args.timeout, retries=args.retries, retry_sleep=args.retry_sleep
    )
    try:
        with DuckDBDocumentStore(db_path) as store:
            summary = ScrapeService(client, store, progress=print_scrape_progress).run(
                ScrapeRequest(
                    params=params,
                    max_pages=None if args.all_pages else args.max_pages,
                    fetch_full_text=not args.no_full_text,
                    fail_on_cap=args.all_pages,
                    split_document_types=not args.combined_document_types,
                    split_origins=args.split_origins,
                    date_field=args.date_field,
                    date_start=args.date_start,
                    date_end=args.date_end,
                    date_chunk_days=args.date_chunk_days,
                )
            )
    finally:
        client.close()
    print(
        f"parsed={summary.parsed_documents} "
        f"unique_documents={summary.unique_documents} db={db_path}"
    )


def run_search(args: argparse.Namespace) -> None:
    if args.limit < 1:
        raise SystemExit("--limit must be >= 1")
    with connect(Path(args.db)) as con:
        rows = search_documents(con, args.term, limit=args.limit)

    for row in rows:
        print(
            f"{row['score']:.4f}\t{row['id']}\t{row['document_type']}\t"
            f"{row['process_number'] or ''}\t{row['snippet']}"
        )


def print_scrape_progress(progress: ScrapeProgress) -> None:
    print(
        f"types={progress.document_types} origins={progress.origins} "
        f"{progress.date_range} page={progress.page} "
        f"parsed={progress.parsed_documents} total_results={progress.total_results}"
    )


def split_csv(value: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in value.split(",") if part.strip())


def validate_scrape_args(args: argparse.Namespace) -> None:
    if args.max_pages < 1:
        raise SystemExit("--max-pages must be >= 1")
    if args.timeout <= 0:
        raise SystemExit("--timeout must be > 0")
    if args.retries < 1:
        raise SystemExit("--retries must be >= 1")
    if args.retry_sleep < 0:
        raise SystemExit("--retry-sleep must be >= 0")
    if not split_csv(args.document_types):
        raise SystemExit("--document-types must contain at least one value")
    if not split_csv(args.origins):
        raise SystemExit("--origins must contain at least one value")
    for option in (
        "decision_start",
        "decision_end",
        "publication_start",
        "publication_end",
    ):
        value = getattr(args, option)
        if value:
            parse_cli_date(value)
