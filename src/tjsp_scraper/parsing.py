from __future__ import annotations

from datetime import date
from html import unescape
import re
import unicodedata
from urllib.parse import urljoin

from selectolax.parser import HTMLParser

from .constants import BASE_URL
from .models import Document


def parse_total_results(html: str) -> int:
    tree = HTMLParser(html)
    total_input = tree.css_first("#hdnTotalResultado")
    raw_total = total_input.attributes.get("value") if total_input else None
    if isinstance(raw_total, str):
        digits = re.sub(r"\D", "", raw_total)
        if digits:
            return int(digits)

    match = re.search(
        r"([\d.]+)\s+documentos\s+encontrados", tree.text(), flags=re.IGNORECASE
    )
    return int(match.group(1).replace(".", "")) if match else 0


def parse_documents(
    html: str, query: str, page_number: int, total_results: int
) -> list[Document]:
    tree = HTMLParser(html)
    documents = []
    for card in tree.css(".resultadoItem"):
        document = parse_card(card)
        document.search_query = query
        document.page_number = page_number
        document.total_results = total_results
        documents.append(document)
    return documents


def parse_card(card_node) -> Document:
    doc_id = (card_node.attributes.get("id") or "").replace("resultado", "")
    if not doc_id:
        raise ValueError("Could not parse result card id")
    document = Document(id=doc_id)

    position = re.search(
        r"Documento\s+(\d+)\s+de\s+\d+", normalize_space(card_node.text())
    )
    if position:
        document.document_position = int(position.group(1))

    process_field = field_node(card_node, "PROCESSO")
    document.document_type = text_first(card_node, ".resValueTipoJurisprudencia")
    document.process_number = text_first(card_node, ".numero-processo")
    document.case_class = text_first(process_field, "span") if process_field else None
    document.state = field_text(card_node, "UF")
    document.judging_body = field_text(card_node, "ORGAO JULGADOR")
    document.decision_date = parse_br_date(field_text(card_node, "DATA DO JULGAMENTO"))
    document.publication_date = parse_br_date(field_text(card_node, "DATA DA PUBLICACAO"))
    document.judge = field_text(card_node, "RELATOR")
    document.decision_text = field_text(card_node, "DECISAO")
    document.summary = field_text(card_node, "EMENTA")
    document.citation = attr_value(card_node, "data-citacao")

    full_text_url = attr_value(card_node, "data-link", class_name="inteiroTeor")
    process_url = attr_value(card_node, "data-link", class_name="consultaProcessual")
    document.full_text_url = urljoin(BASE_URL, full_text_url) if full_text_url else None
    document.process_url = urljoin(BASE_URL, process_url) if process_url else None
    return document


def field_text(card_node, label: str) -> str | None:
    node = field_node(card_node, label)
    return normalize_space(node.text()) or None if node else None


def field_node(card_node, label: str):
    wanted = normalize_key(label)
    for label_node in card_node.css(".resLabel"):
        if normalize_key(label_node.text()) == wanted:
            value_node = next_sibling_with_class(label_node, "resValue")
            if value_node:
                return value_node
    return None


def next_sibling_with_class(node, class_name: str):
    sibling = node.next
    while sibling:
        if class_name in sibling.attributes.get("class", "").split():
            return sibling
        sibling = sibling.next
    return None


def text_first(node, selector: str) -> str | None:
    if not node:
        return None
    selected = node.css_first(selector)
    return normalize_space(selected.text()) or None if selected else None


def attr_value(node, attr: str, class_name: str | None = None) -> str | None:
    selected = node.css_first(f".{class_name}") if class_name else node
    if not selected:
        return None
    value = selected.attributes.get(attr)
    return normalize_space(unescape(value)) or None if value else None


def parse_br_date(value: str | None) -> date | None:
    if not value:
        return None
    match = re.search(r"(\d{2})/(\d{2})/(\d{4})", value)
    if not match:
        return None
    day, month, year = map(int, match.groups())
    try:
        return date(year, month, day)
    except ValueError:
        return None


def html_to_text(raw_html: str) -> str:
    tree = HTMLParser(raw_html)
    for node in tree.css("script, style, head"):
        node.decompose()
    return normalize_space(tree.text())


def normalize_space(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def normalize_key(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    return normalize_space(ascii_text).upper()
