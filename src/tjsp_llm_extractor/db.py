from __future__ import annotations

import duckdb


def init_extraction_db(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS llm_extractions (
            document_id VARCHAR,
            extraction_name VARCHAR,
            model VARCHAR,
            extracted_at TIMESTAMP DEFAULT current_timestamp,
            PRIMARY KEY (document_id, extraction_name, model)
        )
        """
    )


def upsert_extraction_row(
    con: duckdb.DuckDBPyConnection, row: dict[str, object]
) -> None:
    if not row:
        return

    ensure_extraction_columns(con, row)
    columns = list(row)
    quoted_columns = ", ".join(quote_identifier(column) for column in columns)
    placeholders = ", ".join("?" for _ in columns)
    update_columns = [
        column
        for column in columns
        if column not in {"document_id", "extraction_name", "model"}
    ]
    update_assignments = ",\n            ".join(
        f"{quote_identifier(column)} = excluded.{quote_identifier(column)}"
        for column in update_columns
    )
    if update_assignments:
        update_assignments += ",\n            extracted_at = now()"
    else:
        update_assignments = "extracted_at = now()"

    con.execute(
        f"""
        INSERT INTO llm_extractions ({quoted_columns})
        VALUES ({placeholders})
        ON CONFLICT (document_id, extraction_name, model) DO UPDATE SET
            {update_assignments}
        """,
        [row[column] for column in columns],
    )


def ensure_extraction_columns(
    con: duckdb.DuckDBPyConnection, row: dict[str, object]
) -> None:
    existing_columns = {
        column[1]: column[2]
        for column in con.execute("PRAGMA table_info('llm_extractions')").fetchall()
    }
    for column, value in row.items():
        column_type = duckdb_type(column, value)
        if column in existing_columns:
            if should_update_column_type(existing_columns[column], column_type):
                con.execute(
                    f"ALTER TABLE llm_extractions ALTER COLUMN {quote_identifier(column)} "
                    f"SET DATA TYPE {column_type} USING TRY_CAST({quote_identifier(column)} AS {column_type})"
                )
            continue
        con.execute(
            f"ALTER TABLE llm_extractions ADD COLUMN {quote_identifier(column)} "
            f"{column_type}"
        )
        existing_columns[column] = column_type


def duckdb_type(column: str, value: object) -> str:
    if column.endswith(
        ("_evidence_matches_source", "_normalized_valid", "_analysis_ready")
    ):
        return "BOOLEAN"
    if column.endswith(("_numeric_value", "_confidence")):
        return "DOUBLE"
    if isinstance(value, bool):
        return "BOOLEAN"
    if isinstance(value, int | float):
        return "DOUBLE"
    return "VARCHAR"


def should_update_column_type(existing_type: str, desired_type: str) -> bool:
    if existing_type.upper() == desired_type:
        return False
    return desired_type in {"BOOLEAN", "DOUBLE"} and existing_type.upper() == "VARCHAR"


def quote_identifier(identifier: str) -> str:
    escaped = identifier.replace('"', '""')
    return f'"{escaped}"'


def fetch_documents_for_extraction(
    con: duckdb.DuckDBPyConnection,
    *,
    limit: int,
    extraction_name: str,
    model: str,
    missing_only: bool = True,
    where_sql: str = "",
) -> list[dict[str, object]]:
    filters = []
    if where_sql:
        filters.append(f"({where_sql})")
    if missing_only:
        filters.append(
            """
            NOT EXISTS (
                SELECT 1
                FROM llm_extractions extracted
                WHERE extracted.document_id = documents.id
                  AND extracted.extraction_name = ?
                  AND extracted.model = ?
            )
            """
        )

    query = """
        SELECT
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
            search_query
        FROM documents
    """
    params: list[object] = []
    if filters:
        query += " WHERE " + " AND ".join(filters)
        if missing_only:
            params.extend([extraction_name, model])
    query += " ORDER BY scraped_at DESC, id LIMIT ?"
    params.append(limit)

    result = con.execute(query, params)
    columns = [col[0] for col in result.description]
    return [dict(zip(columns, row, strict=True)) for row in result.fetchall()]


def fetch_extraction_rows_for_validation(
    con: duckdb.DuckDBPyConnection,
    *,
    limit: int,
    extraction_name: str,
    model: str,
) -> list[dict[str, object]]:
    extraction_columns = [
        row[1] for row in con.execute("PRAGMA table_info('llm_extractions')").fetchall()
    ]
    selected_extraction_columns = ",\n            ".join(
        f"extracted.{quote_identifier(column)}" for column in extraction_columns
    )
    document_columns = [
        "id",
        "document_type",
        "process_number",
        "case_class",
        "state",
        "judging_body",
        "decision_date",
        "publication_date",
        "judge",
        "decision_text",
        "summary",
        "citation",
        "full_text",
        "source_url",
        "full_text_url",
        "process_url",
        "search_query",
    ]
    selected_document_columns = ",\n            ".join(
        f"documents.{quote_identifier(column)} AS {quote_identifier('document__' + column)}"
        for column in document_columns
    )

    result = con.execute(
        f"""
        SELECT
            {selected_extraction_columns},
            {selected_document_columns}
        FROM llm_extractions extracted
        JOIN documents ON documents.id = extracted.document_id
        WHERE extracted.extraction_name = ?
          AND extracted.model = ?
        ORDER BY extracted.extracted_at DESC, extracted.document_id
        LIMIT ?
        """,
        [extraction_name, model, limit],
    )
    columns = [col[0] for col in result.description]
    return [dict(zip(columns, row, strict=True)) for row in result.fetchall()]
