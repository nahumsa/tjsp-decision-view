from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import duckdb


PUBLIC_COLUMNS = """
    id, document_type, process_number, case_class, state, judging_body,
    decision_date, publication_date, judge, summary, citation,
    source_url, full_text_url, process_url
"""

DETAIL_COLUMNS = f"""
    {PUBLIC_COLUMNS}, decision_text, full_text, search_query,
    page_number, document_position, total_results, scraped_at
"""

INSIGHT_FIELDS = {
    "decision_outcome": "Resultado",
    "awarded_value": "Valor concedido",
    "moral_damages_value": "Danos morais",
    "material_damages_value": "Danos materiais",
    "attorneys_fees": "Honorários",
    "interest_rate": "Juros",
    "monetary_correction": "Correção monetária",
}


class DocumentRepository:
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path

    @contextmanager
    def connect(self) -> Iterator[duckdb.DuckDBPyConnection]:
        if not self.database_path.exists():
            raise FileNotFoundError(f"Database not found: {self.database_path}")
        connection = duckdb.connect(str(self.database_path), read_only=True)
        try:
            yield connection
        finally:
            connection.close()

    def search(
        self,
        query: str,
        *,
        page: int,
        limit: int,
        document_type: str | None,
        date_from: str | None,
        date_to: str | None,
    ) -> tuple[list[dict[str, Any]], int]:
        conditions: list[str] = []
        parameters: list[Any] = []
        score_expression = "NULL::DOUBLE"
        if query.strip():
            score_expression = "fts_main_documents.match_bm25(id, ?)"
            parameters.append(query.strip())
            conditions.append("score IS NOT NULL")
        if document_type:
            conditions.append("document_type = ?")
            parameters.append(document_type)
        if date_from:
            conditions.append("decision_date >= CAST(? AS DATE)")
            parameters.append(date_from)
        if date_to:
            conditions.append("decision_date <= CAST(? AS DATE)")
            parameters.append(date_to)

        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        order = "score DESC, decision_date DESC NULLS LAST" if query.strip() else "decision_date DESC NULLS LAST"
        with self.connect() as connection:
            llm_summary = self._llm_summary_expression(connection)
            if query.strip():
                connection.execute("LOAD fts")
            base = f"""
            SELECT {PUBLIC_COLUMNS}, {llm_summary} AS llm_summary,
                   left(coalesce(summary, decision_text, full_text, ''), 420) AS snippet,
                   {score_expression} AS score
            FROM documents
            """
            offset = (page - 1) * limit
            rows_result = connection.execute(
                f"SELECT * FROM ({base}) AS ranked {where} ORDER BY {order} LIMIT ? OFFSET ?",
                [*parameters, limit, offset],
            )
            rows = self._dict_rows(rows_result)
            count_result = connection.execute(
                f"SELECT count(*) AS total FROM ({base}) AS ranked {where}",
                parameters,
            ).fetchone()
        return rows, int(count_result[0] if count_result else 0)

    def get(self, document_id: str) -> dict[str, Any] | None:
        with self.connect() as connection:
            llm_summary = self._llm_summary_expression(connection)
            result = connection.execute(
                f"SELECT {DETAIL_COLUMNS}, {llm_summary} AS llm_summary "
                "FROM documents WHERE id = ?",
                [document_id],
            )
            rows = self._dict_rows(result)
        return rows[0] if rows else None

    def health(self) -> dict[str, Any]:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT count(*), max(scraped_at) FROM documents"
            ).fetchone()
        return {"documents": int(row[0]), "last_scraped_at": row[1] if row else None}

    def get_insights(self, document_id: str) -> list[dict[str, Any]]:
        with self.connect() as connection:
            tables = {row[0] for row in connection.execute("SHOW TABLES").fetchall()}
            if "llm_extractions" not in tables:
                return []
            columns = {
                row[1]
                for row in connection.execute(
                    "PRAGMA table_info('llm_extractions')"
                ).fetchall()
            }
            available = [field for field in INSIGHT_FIELDS if field in columns]
            if not available:
                return []
            selected = ["extraction_name", "model", "extracted_at"]
            for field in available:
                selected.extend(
                    column
                    for column in (field, f"{field}_evidence", f"{field}_confidence")
                    if column in columns
                )
            quoted = ", ".join(f'"{column}"' for column in selected)
            result = connection.execute(
                f"SELECT {quoted} FROM llm_extractions WHERE document_id = ? "
                "ORDER BY extracted_at DESC",
                [document_id],
            )
            rows = self._dict_rows(result)

        insights: list[dict[str, Any]] = []
        for field in available:
            for row in rows:
                value = row.get(field)
                if value is None or not str(value).strip():
                    continue
                insights.append(
                    {
                        "field": field,
                        "label": INSIGHT_FIELDS[field],
                        "value": value,
                        "evidence": row.get(f"{field}_evidence"),
                        "confidence": row.get(f"{field}_confidence"),
                        "model": row.get("model"),
                    }
                )
                break
        return insights

    @staticmethod
    def _dict_rows(result: duckdb.DuckDBPyConnection) -> list[dict[str, Any]]:
        columns = [column[0] for column in result.description]
        return [dict(zip(columns, row, strict=True)) for row in result.fetchall()]

    @staticmethod
    def _llm_summary_expression(connection: duckdb.DuckDBPyConnection) -> str:
        tables = {
            row[0]
            for row in connection.execute("SHOW TABLES").fetchall()
        }
        if "llm_extractions" not in tables:
            return "NULL::VARCHAR"
        columns = {
            row[1]
            for row in connection.execute(
                "PRAGMA table_info('llm_extractions')"
            ).fetchall()
        }
        if "decision_summary" not in columns:
            return "NULL::VARCHAR"
        return """
            (
                SELECT extracted.decision_summary
                FROM llm_extractions AS extracted
                WHERE extracted.document_id = documents.id
                  AND nullif(trim(extracted.decision_summary), '') IS NOT NULL
                ORDER BY extracted.extracted_at DESC
                LIMIT 1
            )
        """
