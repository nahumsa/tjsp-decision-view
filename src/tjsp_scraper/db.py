from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import duckdb

from .models import Document


def connect(path: Path) -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(path))


def init_db(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS documents (
            id VARCHAR PRIMARY KEY,
            document_type VARCHAR,
            process_number VARCHAR,
            case_class VARCHAR,
            state VARCHAR,
            judging_body VARCHAR,
            decision_date DATE,
            publication_date DATE,
            judge VARCHAR,
            decision_text VARCHAR,
            summary VARCHAR,
            citation VARCHAR,
            full_text VARCHAR,
            source_url VARCHAR,
            full_text_url VARCHAR,
            process_url VARCHAR,
            search_query VARCHAR,
            page_number INTEGER,
            document_position INTEGER,
            total_results INTEGER,
            scraped_at TIMESTAMP DEFAULT current_timestamp
        )
        """
    )


def upsert_documents(con: duckdb.DuckDBPyConnection, documents: Iterable[Document]) -> None:
    rows = [doc.as_row() for doc in documents]
    if not rows:
        return

    con.executemany(
        """
        INSERT INTO documents (
            id,
            document_type,
            process_number,
            case_class,
            state,
            judging_body,
            decision_date,
            publication_date,
            judge,
            decision_text,
            summary,
            citation,
            full_text,
            source_url,
            full_text_url,
            process_url,
            search_query,
            page_number,
            document_position,
            total_results
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (id) DO UPDATE SET
            document_type = excluded.document_type,
            process_number = excluded.process_number,
            case_class = excluded.case_class,
            state = excluded.state,
            judging_body = excluded.judging_body,
            decision_date = excluded.decision_date,
            publication_date = excluded.publication_date,
            judge = excluded.judge,
            decision_text = excluded.decision_text,
            summary = excluded.summary,
            citation = excluded.citation,
            full_text = coalesce(excluded.full_text, documents.full_text),
            source_url = excluded.source_url,
            full_text_url = excluded.full_text_url,
            process_url = excluded.process_url,
            search_query = excluded.search_query,
            page_number = excluded.page_number,
            document_position = excluded.document_position,
            total_results = excluded.total_results,
            scraped_at = now()
        """,
        rows,
    )


def rebuild_fts(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("INSTALL fts")
    con.execute("LOAD fts")
    con.execute(
        """
        PRAGMA create_fts_index(
            'documents',
            'id',
            'document_type',
            'process_number',
            'case_class',
            'judging_body',
            'judge',
            'decision_text',
            'summary',
            'citation',
            'full_text',
            overwrite=1
        )
        """
    )


def search_documents(
    con: duckdb.DuckDBPyConnection, term: str, limit: int = 10
) -> list[dict[str, object]]:
    if limit < 1:
        raise ValueError("limit must be >= 1")
    con.execute("LOAD fts")
    result = con.execute(
        """
        SELECT
            id,
            document_type,
            process_number,
            left(coalesce(summary, decision_text, full_text, ''), 220) AS snippet,
            fts_main_documents.match_bm25(id, ?) AS score
        FROM documents
        WHERE score IS NOT NULL
        ORDER BY score DESC
        LIMIT ?
        """,
        [term, limit],
    )
    columns = [col[0] for col in result.description]
    return [dict(zip(columns, row, strict=True)) for row in result.fetchall()]
