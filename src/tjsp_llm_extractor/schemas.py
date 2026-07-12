from __future__ import annotations

import math

from pydantic import BaseModel, ConfigDict, Field, field_validator


DEFAULT_EXTRACTION_NAME = "legal_values_v1"
DEFAULT_EXTRACTION_FIELDS = {
    "decision_summary": (
        "Resumo claro e autossuficiente da decisão em português brasileiro, em 2 a 3 "
        "frases. Identifique a controvérsia, o fundamento determinante e o resultado, "
        "sem inventar fatos, valores ou fundamentos e sem repetir cabeçalhos da ementa."
    ),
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


def optional_string(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def align_extracted_values(
    fields: list[ExtractionField], values: list[ExtractedValue]
) -> list[ExtractedValue]:
    by_name = {value.field_name: value for value in values}
    return [
        by_name.get(field.name)
        or ExtractedValue(
            field_name=field.name,
            field_value=None,
            normalized_value=None,
            evidence=None,
            confidence=0.0,
            notes="Field was not returned by the model.",
        )
        for field in fields
    ]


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
        name, description = (part.strip() for part in value.split(":", 1))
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
        {name for name in generated_columns if generated_columns.count(name) > 1}
    )
    if duplicate_columns:
        raise ValueError(
            "Extraction field names generate duplicate output columns: "
            f"{', '.join(duplicate_columns)}"
        )

    reserved = {"document_id", "extraction_name", "model", "extracted_at"}
    collisions = sorted(reserved.intersection(generated_columns))
    if collisions:
        raise ValueError(
            "Extraction field names conflict with metadata columns: "
            f"{', '.join(collisions)}"
        )
    return fields


def generated_extraction_columns(fields: list[ExtractionField]) -> list[str]:
    suffixes = (
        "",
        "_normalized",
        "_evidence",
        "_confidence",
        "_notes",
        "_evidence_matches_source",
        "_normalized_valid",
        "_numeric_value",
        "_numeric_unit",
        "_analysis_ready",
        "_validation_notes",
    )
    return [f"{field.name}{suffix}" for field in fields for suffix in suffixes]
