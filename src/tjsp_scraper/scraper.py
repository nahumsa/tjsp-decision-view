"""Backward-compatible imports for the original scraper module."""

from .http import TJSPClient
from .parsing import (
    attr_value,
    field_node,
    field_text,
    html_to_text,
    next_sibling_with_class,
    normalize_key,
    normalize_space,
    parse_br_date,
    parse_card,
    parse_documents,
    parse_total_results,
    text_first,
)

__all__ = [
    "TJSPClient",
    "attr_value",
    "field_node",
    "field_text",
    "html_to_text",
    "next_sibling_with_class",
    "normalize_key",
    "normalize_space",
    "parse_br_date",
    "parse_card",
    "parse_documents",
    "parse_total_results",
    "text_first",
]
