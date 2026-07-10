from __future__ import annotations

import argparse
import os
from pathlib import Path

from tjsp_scraper.constants import DEFAULT_DB_PATH
from tjsp_scraper.db import connect, init_db

from .repository import DuckDBExtractionRepository, init_extraction_db
from .client import (
    DEFAULT_API_MODE,
    DEFAULT_MAX_RETRIES,
    DEFAULT_MAX_INPUT_CHARS,
    DEFAULT_RETRY_DELAY_SECONDS,
    OpenAIValueExtractor,
)
from .schemas import (
    DEFAULT_EXTRACTION_NAME,
    parse_extraction_fields,
)
from .service import ExtractionProgress, ExtractionRequest, ExtractionService


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    run_extract(args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tjsp-llm-extractor",
        description="Extract structured values from scraped TJSP documents into DuckDB.",
    )
    parser.add_argument("--db", default=DEFAULT_DB_PATH, help="DuckDB file")
    parser.add_argument(
        "--model",
        required=True,
        help="LLM model name used for extraction",
    )
    parser.add_argument(
        "--api-key",
        default=None,
        help="API key for the LLM provider. Defaults to OPENAI_API_KEY.",
    )
    parser.add_argument(
        "--base-url",
        default=None,
        help=(
            "OpenAI-compatible API base URL. "
            "Defaults to OPENAI_BASE_URL or the OpenAI SDK default."
        ),
    )
    parser.add_argument(
        "--api-mode",
        choices=("responses", "chat"),
        default=DEFAULT_API_MODE,
        help="API surface to use. Use chat for providers without Responses API support.",
    )
    parser.add_argument(
        "--extraction-name",
        default=DEFAULT_EXTRACTION_NAME,
        help="Logical extraction run name stored with each value",
    )
    parser.add_argument(
        "--field",
        action="append",
        dest="extract_fields",
        help=(
            "Field to extract as name:description. Can be repeated. "
            "Defaults to common legal and monetary judgment fields."
        ),
    )
    parser.add_argument("--limit", type=int, default=25, help="Maximum documents to process")
    parser.add_argument(
        "--where",
        default="",
        help="Optional SQL predicate applied to the documents table",
    )
    parser.add_argument(
        "--include-existing",
        action="store_true",
        help="Re-extract documents that already have rows for this extraction/model",
    )
    parser.add_argument(
        "--validate-existing",
        action="store_true",
        help=(
            "Do not call the LLM. Recompute evidence, normalization, numeric, and "
            "analysis-ready guardrail columns for existing extraction rows."
        ),
    )
    parser.add_argument(
        "--max-input-chars",
        type=int,
        default=DEFAULT_MAX_INPUT_CHARS,
        help="Maximum document characters sent to OpenAI per row",
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=DEFAULT_MAX_RETRIES,
        help="Retries for each LLM extraction after request or response parsing failure",
    )
    parser.add_argument(
        "--retry-delay-seconds",
        type=float,
        default=DEFAULT_RETRY_DELAY_SECONDS,
        help="Seconds to wait between LLM extraction retries",
    )
    return parser


def run_extract(args: argparse.Namespace) -> None:
    validate_args(args)
    try:
        fields = parse_extraction_fields(args.extract_fields)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc

    with connect(Path(args.db)) as con:
        init_db(con)
        init_extraction_db(con)
        request = ExtractionRequest(
            extraction_name=args.extraction_name,
            model=args.model,
            limit=args.limit,
            include_existing=args.include_existing,
            where_sql=args.where,
        )
        service = ExtractionService(
            DuckDBExtractionRepository(con), progress=print_progress
        )
        if args.validate_existing:
            summary = service.validate_existing(request, fields)
            print(
                f"validated_documents={summary.documents} "
                f"validated_values={summary.values} extraction_name={args.extraction_name} "
                f"model={args.model} db={args.db}"
            )
            return

        try:
            summary = service.extract(
                request,
                fields,
                lambda: OpenAIValueExtractor(
                    model=args.model,
                    max_input_chars=args.max_input_chars,
                    api_mode=args.api_mode,
                    api_key=args.api_key or os.getenv("OPENAI_API_KEY"),
                    base_url=args.base_url or os.getenv("OPENAI_BASE_URL"),
                    max_retries=args.max_retries,
                    retry_delay_seconds=args.retry_delay_seconds,
                ),
            )
        except ValueError as exc:
            raise SystemExit(str(exc)) from exc

    print(
        f"documents={summary.documents} extracted_values={summary.values} "
        f"extraction_name={args.extraction_name} db={args.db}"
    )


def print_progress(progress: ExtractionProgress) -> None:
    print(
        progress_message(
            index=progress.index,
            total=progress.total,
            document_id=progress.document_id,
            status=progress.status,
            extracted_values=progress.extracted_values,
        )
    )


def progress_message(
    *,
    index: int,
    total: int,
    document_id: str,
    status: str,
    extracted_values: int,
) -> str:
    percent = (index / total) * 100 if total else 100.0
    return (
        f"progress={index}/{total} ({percent:.1f}%) "
        f"status={status} document={document_id} "
        f"extracted_values={extracted_values}"
    )


def validate_args(args: argparse.Namespace) -> None:
    if args.limit < 1:
        raise SystemExit("--limit must be >= 1")
    if args.max_input_chars < 1:
        raise SystemExit("--max-input-chars must be >= 1")
    if args.max_retries < 0:
        raise SystemExit("--max-retries must be >= 0")
    if args.retry_delay_seconds < 0:
        raise SystemExit("--retry-delay-seconds must be >= 0")
