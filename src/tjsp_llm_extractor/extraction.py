from __future__ import annotations

import json
import math
import re
import time
from typing import Any, cast

from openai import OpenAI
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator


DEFAULT_EXTRACTION_NAME = "legal_values_v1"
DEFAULT_EXTRACTION_MODEL = "gpt-4.1-mini"
DEFAULT_MAX_INPUT_CHARS = 24000
DEFAULT_API_MODE = "responses"
DEFAULT_MAX_RETRIES = 3
DEFAULT_RETRY_DELAY_SECONDS = 2.0
MIN_ANALYSIS_CONFIDENCE = 0.8

QUANTITATIVE_FIELD_KINDS = {
    "claim_value": "money",
    "awarded_value": "money",
    "moral_damages_value": "money",
    "material_damages_value": "money",
    "attorneys_fees": "money_or_percent",
    "interest_rate": "percent",
}

DEFAULT_EXTRACTION_FIELDS = {
    "decision_outcome": "Resultado prático do julgamento ou decisão.",
    "claim_value": "Valor da causa ou valor pedido, se mencionado.",
    "awarded_value": "Valor total concedido, arbitrado ou mantido pela decisão.",
    "moral_damages_value": "Valor de indenização por dano moral.",
    "material_damages_value": "Valor de indenização por dano material.",
    "attorneys_fees": "Honorários advocatícios, incluindo percentual ou base de cálculo.",
    "interest_rate": "Taxa de juros aplicada.",
    "monetary_correction": "Índice ou regra de correção monetária aplicada.",
}


class ExtractionField(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    description: str

    @field_validator("name", "description", mode="before")
    @classmethod
    def normalize_required_text(cls, value: object) -> str:
        text = optional_string(value)
        if text is None:
            raise ValueError("must not be empty")
        return text


class ExtractedValue(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    field_name: str
    field_value: str | None
    normalized_value: str | None
    evidence: str | None
    confidence: float = Field(ge=0, le=1)
    notes: str | None

    @field_validator(
        "field_name",
        "field_value",
        "normalized_value",
        "evidence",
        "notes",
        mode="before",
    )
    @classmethod
    def normalize_text(cls, value: object) -> str | None:
        return optional_string(value)

    @field_validator("confidence", mode="before")
    @classmethod
    def normalize_confidence(cls, value: object) -> float:
        if not isinstance(value, int | float):
            return 0.0
        confidence = float(value)
        if not math.isfinite(confidence):
            return 0.0
        return max(0.0, min(1.0, confidence))


class ExtractionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    extracted_values: list[ExtractedValue]


class OpenAIValueExtractor:
    def __init__(
        self,
        *,
        model: str = DEFAULT_EXTRACTION_MODEL,
        max_input_chars: int = DEFAULT_MAX_INPUT_CHARS,
        api_mode: str = DEFAULT_API_MODE,
        api_key: str | None = None,
        base_url: str | None = None,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_delay_seconds: float = DEFAULT_RETRY_DELAY_SECONDS,
        client: OpenAI | None = None,
    ) -> None:
        self.model = model
        self.max_input_chars = max_input_chars
        self.api_mode = api_mode
        self.max_retries = max(0, max_retries)
        self.retry_delay_seconds = max(0.0, retry_delay_seconds)
        self.client = client or OpenAI(api_key=api_key, base_url=base_url)

    def extract(
        self, document: dict[str, object], fields: list[ExtractionField]
    ) -> list[ExtractedValue]:
        attempts = self.max_retries + 1
        last_error: Exception | None = None
        for attempt in range(1, attempts + 1):
            try:
                return self._extract_once(document, fields)
            except Exception as exc:
                last_error = exc
                if attempt == attempts:
                    break
                if self.retry_delay_seconds:
                    time.sleep(self.retry_delay_seconds)

        assert last_error is not None
        raise ValueError(
            f"LLM extraction failed after {attempts} attempt(s): {last_error}"
        ) from last_error

    def _extract_once(
        self, document: dict[str, object], fields: list[ExtractionField]
    ) -> list[ExtractedValue]:
        if self.api_mode == "chat":
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                        "Extract structured values from Brazilian court decision text. "
                        "Use only the supplied document. Return only valid JSON matching "
                        "this shape: {\"extracted_values\":[{\"field_name\":\"...\","
                            "\"field_value\":null,\"normalized_value\":null,"
                            "\"evidence\":null,\"confidence\":0,\"notes\":null}]}. "
                            "Evidence must be a short exact substring copied from the document, "
                            "without ellipses or markdown. For monetary normalized values, use "
                            "a decimal string such as 7500.00, or null when absent/ambiguous. "
                            "For percentages, use a decimal percentage string such as 10.00."
                        ),
                    },
                    {
                        "role": "user",
                        "content": self._build_prompt(document, fields),
                    },
                ],
                response_format={"type": "json_object"},
            )
            payload = parse_extraction_payload(response)
            return align_extracted_values(fields, payload.extracted_values)

        response = self.client.responses.create(
            model=self.model,
            input=[
                {
                    "role": "developer",
                    "content": (
                        "Extract structured values from Brazilian court decision text. "
                        "Use only the supplied document. If a field is not present, "
                        "return null for field_value and normalized_value, confidence 0, "
                        "and a short note. Evidence must be a short exact substring copied "
                        "from the document, without ellipses or markdown. For monetary "
                        "normalized values, use a decimal string such as 7500.00, or null "
                        "when absent/ambiguous. For percentages, use a decimal percentage "
                        "string such as 10.00."
                    ),
                },
                {
                    "role": "user",
                    "content": self._build_prompt(document, fields),
                },
            ],
            text=cast(Any, {"format": extraction_response_format()}),
            store=False,
        )
        payload = parse_extraction_payload(response)
        return align_extracted_values(fields, payload.extracted_values)

    def _build_prompt(
        self, document: dict[str, object], fields: list[ExtractionField]
    ) -> str:
        field_lines = "\n".join(
            f"- {field.name}: {field.description}" for field in fields
        )
        text = document_text(document, max_chars=self.max_input_chars)
        return (
            "Extract these fields:\n"
            f"{field_lines}\n\n"
            "Document:\n"
            f"{text}"
        )


def extraction_response_format() -> dict[str, object]:
    schema = ExtractionResponse.model_json_schema()
    return {
        "type": "json_schema",
        "name": "tjsp_value_extraction",
        "strict": True,
        "schema": inline_json_schema_refs(schema),
    }


def parse_extraction_payload(response: object) -> ExtractionResponse:
    text = response_text(response)
    if not text:
        raise ValueError(
            "LLM response did not contain text output. The provider may not support "
            "the OpenAI Responses API or structured output format used by this extractor."
        )

    raw_payload = parse_json_with_fallbacks(text)
    if raw_payload is None:
        preview = text[:500].replace("\n", " ")
        raise ValueError(
            "LLM response was not valid JSON. The provider may not support structured "
            f"JSON schema output for the Responses API. Response preview: {preview!r}"
        )

    try:
        return ExtractionResponse.model_validate(raw_payload)
    except ValidationError as exc:
        raise ValueError(
            "LLM response JSON did not match the expected extraction schema: "
            f"{exc.errors(include_url=False)}"
        ) from exc


def parse_json_with_fallbacks(text: str) -> object | None:
    candidates = []
    stripped = text.strip()
    candidates.append(stripped)

    unfenced = strip_markdown_json_fence(stripped)
    candidates.append(unfenced)

    for candidate in list(candidates):
        extracted = extract_first_json_object(candidate)
        if extracted:
            candidates.append(extracted)

    seen = set()
    for candidate in candidates:
        for repaired in (
            candidate,
            remove_trailing_json_commas(candidate),
            close_incomplete_json(candidate),
            remove_trailing_json_commas(close_incomplete_json(candidate)),
            close_incomplete_json(remove_trailing_json_commas(candidate)),
        ):
            if not repaired or repaired in seen:
                continue
            seen.add(repaired)
            try:
                return json.loads(repaired)
            except json.JSONDecodeError:
                continue
    return None


def strip_markdown_json_fence(text: str) -> str:
    if not text.startswith("```"):
        return text
    lines = text.splitlines()
    if len(lines) >= 2 and lines[-1].strip() == "```":
        return "\n".join(lines[1:-1]).strip()
    return text


def extract_first_json_object(text: str) -> str | None:
    start = text.find("{")
    if start < 0:
        return None

    stack: list[str] = []
    in_string = False
    escaped = False
    for index, char in enumerate(text[start:], start=start):
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
            continue
        if char == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if char == "{":
            stack.append("}")
            continue
        if char == "[":
            stack.append("]")
            continue
        if char in "}]":
            if not stack or stack[-1] != char:
                return None
            stack.pop()
            if not stack:
                return text[start : index + 1].strip()

    return text[start:].strip()


def remove_trailing_json_commas(text: str) -> str:
    result: list[str] = []
    in_string = False
    escaped = False
    index = 0
    while index < len(text):
        char = text[index]
        if escaped:
            result.append(char)
            escaped = False
            index += 1
            continue
        if char == "\\":
            result.append(char)
            escaped = True
            index += 1
            continue
        if char == '"':
            result.append(char)
            in_string = not in_string
            index += 1
            continue
        if char == "," and not in_string:
            lookahead = index + 1
            while lookahead < len(text) and text[lookahead].isspace():
                lookahead += 1
            if lookahead < len(text) and text[lookahead] in "}]":
                index += 1
                continue
        result.append(char)
        index += 1
    return "".join(result)


def close_incomplete_json(text: str) -> str:
    stack: list[str] = []
    in_string = False
    escaped = False
    for char in text:
        if escaped:
            escaped = False
            continue
        if char == "\\":
            escaped = True
            continue
        if char == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if char == "{":
            stack.append("}")
        elif char == "[":
            stack.append("]")
        elif char in "}]":
            if stack and stack[-1] == char:
                stack.pop()
            else:
                return text

    if in_string:
        return text
    return text + "".join(reversed(stack))


def response_text(response: object) -> str:
    direct_text = getattr(response, "output_text", None)
    if isinstance(direct_text, str) and direct_text.strip():
        return direct_text.strip()

    response_dict = response_to_dict(response)
    for item in response_dict.get("output", []) or []:
        for content in item.get("content", []) or []:
            text = content.get("text")
            if isinstance(text, str) and text.strip():
                return text.strip()

    for choice in response_dict.get("choices", []) or []:
        message = choice.get("message") or {}
        content = message.get("content")
        if isinstance(content, str) and content.strip():
            return content.strip()

    return ""


def response_to_dict(response: object) -> dict[str, Any]:
    if isinstance(response, dict):
        return cast(dict[str, Any], response)
    model_dump = getattr(response, "model_dump", None)
    if callable(model_dump):
        data = model_dump()
        if isinstance(data, dict):
            return data
    to_dict = getattr(response, "to_dict", None)
    if callable(to_dict):
        data = to_dict()
        if isinstance(data, dict):
            return data
    return {}


def inline_json_schema_refs(schema: dict[str, Any]) -> dict[str, Any]:
    defs = schema.pop("$defs", {})
    if not defs:
        return schema
    return resolve_json_schema_refs(schema, defs)


def resolve_json_schema_refs(value: Any, defs: dict[str, Any]) -> Any:
    if isinstance(value, list):
        return [resolve_json_schema_refs(item, defs) for item in value]
    if not isinstance(value, dict):
        return value

    ref = value.get("$ref")
    if isinstance(ref, str) and ref.startswith("#/$defs/"):
        key = ref.rsplit("/", 1)[-1]
        resolved = defs.get(key)
        if resolved is None:
            return value
        merged = {
            **resolved,
            **{item_key: item for item_key, item in value.items() if item_key != "$ref"},
        }
        return resolve_json_schema_refs(merged, defs)

    return {
        key: resolve_json_schema_refs(item, defs)
        for key, item in value.items()
        if key not in {"title", "default"}
    }


def default_extraction_fields() -> list[ExtractionField]:
    return [
        ExtractionField(name=name, description=description)
        for name, description in DEFAULT_EXTRACTION_FIELDS.items()
    ]


def parse_extraction_fields(values: list[str] | None) -> list[ExtractionField]:
    if not values:
        return validate_extraction_fields(default_extraction_fields())

    fields = []
    for value in values:
        if ":" not in value:
            raise ValueError(
                f"Invalid extraction field {value!r}; expected name:description"
            )
        name, description = value.split(":", 1)
        name = name.strip()
        description = description.strip()
        if not name or not description:
            raise ValueError(
                f"Invalid extraction field {value!r}; expected name:description"
            )
        fields.append(ExtractionField(name=name, description=description))
    return validate_extraction_fields(fields)


def validate_extraction_fields(
    fields: list[ExtractionField],
) -> list[ExtractionField]:
    field_names = [field.name for field in fields]
    duplicates = sorted(
        {field_name for field_name in field_names if field_names.count(field_name) > 1}
    )
    if duplicates:
        raise ValueError(f"Duplicate extraction field names: {', '.join(duplicates)}")

    generated_columns = generated_extraction_columns(fields)
    duplicate_columns = sorted(
        {
            column_name
            for column_name in generated_columns
            if generated_columns.count(column_name) > 1
        }
    )
    if duplicate_columns:
        raise ValueError(
            "Extraction field names generate duplicate output columns: "
            f"{', '.join(duplicate_columns)}"
        )

    reserved_columns = {"document_id", "extraction_name", "model", "extracted_at"}
    collisions = sorted(reserved_columns.intersection(generated_columns))
    if collisions:
        raise ValueError(
            "Extraction field names conflict with metadata columns: "
            f"{', '.join(collisions)}"
        )

    return fields


def generated_extraction_columns(fields: list[ExtractionField]) -> list[str]:
    return [
        column_name
        for field in fields
        for column_name in extraction_columns(field.name) + guardrail_columns(field.name)
    ]


def extraction_columns(field_name: str) -> tuple[str, str, str, str, str]:
    return (
        field_name,
        f"{field_name}_normalized",
        f"{field_name}_evidence",
        f"{field_name}_confidence",
        f"{field_name}_notes",
    )


def guardrail_columns(field_name: str) -> tuple[str, ...]:
    return (
        f"{field_name}_evidence_matches_source",
        f"{field_name}_normalized_valid",
        f"{field_name}_numeric_value",
        f"{field_name}_numeric_unit",
        f"{field_name}_analysis_ready",
        f"{field_name}_validation_notes",
    )


def document_text(document: dict[str, object], *, max_chars: int) -> str:
    sections = [
        ("id", document.get("id")),
        ("document_type", document.get("document_type")),
        ("process_number", document.get("process_number")),
        ("case_class", document.get("case_class")),
        ("state", document.get("state")),
        ("judging_body", document.get("judging_body")),
        ("decision_date", document.get("decision_date")),
        ("publication_date", document.get("publication_date")),
        ("judge", document.get("judge")),
        ("decision_text", document.get("decision_text")),
        ("summary", document.get("summary")),
        ("citation", document.get("citation")),
        ("full_text", document.get("full_text")),
        ("source_url", document.get("source_url")),
        ("full_text_url", document.get("full_text_url")),
        ("process_url", document.get("process_url")),
        ("search_query", document.get("search_query")),
    ]
    text = "\n\n".join(
        f"{name}: {value}" for name, value in sections if value not in (None, "")
    )
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n\n[truncated]"


def align_extracted_values(
    fields: list[ExtractionField], values: list[ExtractedValue]
) -> list[ExtractedValue]:
    by_name = {value.field_name: value for value in values}
    aligned = []
    for field in fields:
        value = by_name.get(field.name)
        if value:
            aligned.append(value)
            continue
        aligned.append(
            ExtractedValue(
                field_name=field.name,
                field_value=None,
                normalized_value=None,
                evidence=None,
                confidence=0.0,
                notes="Field was not returned by the model.",
            )
        )
    return aligned


def optional_string(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def extracted_data_row(
    *,
    document_id: str,
    extraction_name: str,
    model: str,
    values: list[ExtractedValue],
    document: dict[str, object] | None = None,
) -> dict[str, object]:
    row: dict[str, object] = {
        "document_id": document_id,
        "extraction_name": extraction_name,
        "model": model,
    }
    for value in values:
        (
            value_column,
            normalized_column,
            evidence_column,
            confidence_column,
            notes_column,
        ) = extraction_columns(value.field_name)
        row[value_column] = value.field_value
        row[normalized_column] = value.normalized_value
        row[evidence_column] = value.evidence
        row[confidence_column] = value.confidence
        row[notes_column] = value.notes
        row.update(guardrail_values(value, document=document))
    return row


def extracted_values_from_row(
    fields: list[ExtractionField], row: dict[str, object]
) -> list[ExtractedValue]:
    values = []
    for field in fields:
        values.append(
            ExtractedValue(
                field_name=field.name,
                field_value=optional_string(row.get(field.name)),
                normalized_value=optional_string(row.get(f"{field.name}_normalized")),
                evidence=optional_string(row.get(f"{field.name}_evidence")),
                confidence=numeric_confidence(row.get(f"{field.name}_confidence")),
                notes=optional_string(row.get(f"{field.name}_notes")),
            )
        )
    return values


def numeric_confidence(value: object) -> float:
    return float(value) if isinstance(value, int | float) else 0.0


def document_from_validation_row(row: dict[str, object]) -> dict[str, object]:
    prefix = "document__"
    return {
        key.removeprefix(prefix): value
        for key, value in row.items()
        if key.startswith(prefix)
    }


def guardrail_values(
    value: ExtractedValue, *, document: dict[str, object] | None
) -> dict[str, object]:
    field_name = value.field_name
    evidence_matches = evidence_matches_source(value.evidence, document)
    numeric_value, numeric_unit, numeric_note = parsed_quantitative_value(value)
    normalized_valid, normalized_note = normalized_value_is_valid(value)
    evidence_usable = (
        evidence_matches is True
        and value.evidence is not None
        and not has_non_exact_evidence_markers(value.evidence)
    )
    validation_notes = [
        note
        for note in (
            evidence_validation_note(value, evidence_matches),
            normalized_note,
            numeric_note,
            confidence_validation_note(value),
        )
        if note
    ]

    if field_name in QUANTITATIVE_FIELD_KINDS:
        analysis_ready = (
            value.field_value is not None
            and value.confidence >= MIN_ANALYSIS_CONFIDENCE
            and evidence_usable
            and normalized_valid is True
            and numeric_value is not None
        )
    else:
        analysis_ready = (
            value.field_value is not None
            and value.confidence >= MIN_ANALYSIS_CONFIDENCE
            and evidence_usable
        )

    return {
        f"{field_name}_evidence_matches_source": evidence_matches,
        f"{field_name}_normalized_valid": normalized_valid,
        f"{field_name}_numeric_value": numeric_value,
        f"{field_name}_numeric_unit": numeric_unit,
        f"{field_name}_analysis_ready": analysis_ready,
        f"{field_name}_validation_notes": "; ".join(validation_notes) or None,
    }


def evidence_matches_source(
    evidence: str | None, document: dict[str, object] | None
) -> bool | None:
    if evidence is None:
        return None
    if document is None:
        return None

    source = document_text(document, max_chars=10_000_000)
    if evidence in source:
        return True

    return normalized_whitespace(evidence).lower() in normalized_whitespace(source).lower()


def evidence_validation_note(
    value: ExtractedValue, evidence_matches: bool | None
) -> str | None:
    if value.field_value is None:
        return None
    if value.evidence is None:
        return "missing evidence for extracted value"
    if evidence_matches is False:
        return "evidence was not found in source text"
    if has_non_exact_evidence_markers(value.evidence):
        return "evidence contains non-exact excerpt markers"
    return None


def normalized_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def has_non_exact_evidence_markers(text: str) -> bool:
    return "..." in text or "…" in text or "**" in text


def normalized_value_is_valid(value: ExtractedValue) -> tuple[bool | None, str | None]:
    if value.field_value is None:
        return None, None
    kind = QUANTITATIVE_FIELD_KINDS.get(value.field_name)
    if kind is None:
        return True, None
    if value.normalized_value is None:
        return False, "missing normalized value for quantitative field"

    parsed = parse_quantitative_numbers(value.normalized_value, kind)
    if len(parsed) == 1:
        return True, None
    if len(parsed) > 1:
        return False, "normalized value contains multiple numeric values"
    return False, "normalized value is not a parseable decimal or percentage"


def parsed_quantitative_value(
    value: ExtractedValue,
) -> tuple[float | None, str | None, str | None]:
    kind = QUANTITATIVE_FIELD_KINDS.get(value.field_name)
    if kind is None or value.field_value is None:
        return None, None, None

    if kind == "money_or_percent" and context_indicates_percent(value):
        normalized = parse_single_decimal(value.normalized_value)
        if normalized is not None:
            return normalized, "percent", None

    candidates = [
        candidate
        for candidate in (value.normalized_value, value.field_value, value.evidence)
        if candidate
    ]
    for candidate in candidates:
        parsed = parse_quantitative_numbers(candidate, kind)
        if len(parsed) == 1:
            return parsed[0]

    all_parsed = [
        parsed_value
        for candidate in candidates
        for parsed_value in parse_quantitative_numbers(candidate, kind)
    ]
    if len(all_parsed) > 1:
        return None, None, "quantitative value is ambiguous; multiple numbers found"
    return None, None, "quantitative value is not parseable"


def context_indicates_percent(value: ExtractedValue) -> bool:
    return any(
        text and ("%" in text or "percent" in text.lower())
        for text in (value.field_value, value.evidence, value.notes)
    )


def parse_single_decimal(text: str | None) -> float | None:
    if text is None:
        return None
    if not re.fullmatch(r"\d+(?:[.,]\d+)?", text.strip()):
        return None
    return parse_decimal_number(text)


def parse_quantitative_numbers(text: str, kind: str) -> list[tuple[float, str, None]]:
    if kind == "percent":
        return [(value, "percent", None) for value in parse_percent_numbers(text)]
    if kind == "money":
        return [(value, "BRL", None) for value in parse_money_numbers(text)]
    if kind == "money_or_percent":
        percentages = [(value, "percent", None) for value in parse_percent_numbers(text)]
        if percentages:
            return percentages
        return [(value, "BRL", None) for value in parse_money_numbers(text)]
    return []


def parse_percent_numbers(text: str) -> list[float]:
    values = []
    for match in re.finditer(r"(?<!\d)(\d{1,3}(?:[.,]\d+)?)\s*%", text):
        parsed = parse_decimal_number(match.group(1))
        if parsed is not None:
            values.append(parsed)
    return values


def parse_money_numbers(text: str) -> list[float]:
    values = []
    money_pattern = re.compile(
        r"(?:R\$\s*)?(\d{1,3}(?:\.\d{3})*,\d{2}|\d+(?:\.\d{2})?)"
    )
    for match in money_pattern.finditer(text):
        parsed = parse_decimal_number(match.group(1))
        if parsed is not None:
            values.append(parsed)
    return values


def parse_decimal_number(text: str) -> float | None:
    value = text.strip()
    if not re.fullmatch(r"\d+(?:[.,]\d+)?|\d{1,3}(?:\.\d{3})*,\d+", value):
        return None
    if "," in value:
        value = value.replace(".", "").replace(",", ".")
    try:
        return float(value)
    except ValueError:
        return None


def confidence_validation_note(value: ExtractedValue) -> str | None:
    if value.field_value is None or value.confidence >= MIN_ANALYSIS_CONFIDENCE:
        return None
    return f"confidence below analysis threshold {MIN_ANALYSIS_CONFIDENCE:g}"
