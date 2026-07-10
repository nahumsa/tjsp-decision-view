from __future__ import annotations

from abc import ABC, abstractmethod
from html import unescape
from html.parser import HTMLParser
import re
import unicodedata

from bs4 import BeautifulSoup
from lxml import html as lxml_html
from pyquery import PyQuery as pq
from selectolax.parser import HTMLParser as SelectolaxHTMLParser

from .models import ParsedDocument, ParserResult


class ResultParser(ABC):
    name: str

    @abstractmethod
    def parse(self, html: str) -> ParserResult:
        raise NotImplementedError


class SelectolaxParser(ResultParser):
    name = "selectolax"

    def parse(self, html: str) -> ParserResult:
        tree = SelectolaxHTMLParser(html)
        return ParserResult(
            name=self.name,
            total_results=parse_total_results_selectolax(tree),
            documents=[
                ParsedDocument(
                    id=(node.attributes.get("id") or "").replace("resultado", ""),
                    document_type=text_first_selectolax(node, ".resValueTipoJurisprudencia"),
                    process_number=text_first_selectolax(node, ".numero-processo"),
                    judging_body=field_text_selectolax(node, "ORGAO JULGADOR"),
                    decision_text=field_text_selectolax(node, "DECISAO"),
                    summary=field_text_selectolax(node, "EMENTA"),
                )
                for node in tree.css(".resultadoItem")
            ],
        )


class LxmlParser(ResultParser):
    name = "lxml"

    def parse(self, html: str) -> ParserResult:
        tree = lxml_html.fromstring(html)
        return ParserResult(
            name=self.name,
            total_results=parse_total_results_lxml(tree),
            documents=[
                ParsedDocument(
                    id=(node.get("id") or "").replace("resultado", ""),
                    document_type=text_first_lxml(node, './/*[contains(@class, "resValueTipoJurisprudencia")]'),
                    process_number=text_first_lxml(node, './/*[contains(@class, "numero-processo")]'),
                    judging_body=field_text_lxml(node, "ORGAO JULGADOR"),
                    decision_text=field_text_lxml(node, "DECISAO"),
                    summary=field_text_lxml(node, "EMENTA"),
                )
                for node in tree.xpath('//*[contains(@class, "resultadoItem")]')
            ],
        )


class BeautifulSoupHtmlParser(ResultParser):
    name = "beautifulsoup4"

    def parse(self, html: str) -> ParserResult:
        soup = BeautifulSoup(html, "html.parser")
        return parse_beautifulsoup(self.name, soup)


class BeautifulSoupLxmlParser(ResultParser):
    name = "beautifulsoup4_lxml"

    def parse(self, html: str) -> ParserResult:
        soup = BeautifulSoup(html, "lxml")
        return parse_beautifulsoup(self.name, soup)


class PyQueryParser(ResultParser):
    name = "pyquery"

    def parse(self, html: str) -> ParserResult:
        document = pq(html)
        docs = []
        for item in document(".resultadoItem").items():
            docs.append(
                ParsedDocument(
                    id=(item.attr("id") or "").replace("resultado", ""),
                    document_type=normalize_space(item(".resValueTipoJurisprudencia").eq(0).text()),
                    process_number=normalize_space(item(".numero-processo").eq(0).text()),
                    judging_body=field_text_pyquery(item, "ORGAO JULGADOR"),
                    decision_text=field_text_pyquery(item, "DECISAO"),
                    summary=field_text_pyquery(item, "EMENTA"),
                )
            )
        return ParserResult(
            name=self.name,
            total_results=parse_total_results_pyquery(document),
            documents=docs,
        )


PARSERS: dict[str, type[ResultParser]] = {
    parser.name: parser
    for parser in (
        SelectolaxParser,
        LxmlParser,
        BeautifulSoupHtmlParser,
        BeautifulSoupLxmlParser,
        PyQueryParser,
    )
}


def parser_names() -> tuple[str, ...]:
    return tuple(PARSERS)


def build_parser(name: str) -> ResultParser:
    return PARSERS[name]()


def parse_total_results_regex(html: str) -> int:
    input_match = re.search(
        r"<input\b(?=[^>]*\bid=['\"]hdnTotalResultado['\"])[^>]*>",
        html,
        flags=re.IGNORECASE,
    )
    match = (
        re.search(r"\bvalue=['\"]([\d.]*)['\"]", input_match.group(), re.IGNORECASE)
        if input_match
        else None
    )
    if match:
        return parse_total_value(match.group(1))
    match = re.search(r"([\d.]+)\s+documentos\s+encontrados", html, flags=re.IGNORECASE)
    if match:
        return parse_total_value(match.group(1))
    return 0


def parse_total_results_selectolax(tree: SelectolaxHTMLParser) -> int:
    node = tree.css_first("#hdnTotalResultado")
    value = node.attributes.get("value") if node else None
    if isinstance(value, str) and value:
        return parse_total_value(value)
    return parse_total_results_regex(tree.text())


def text_first_selectolax(node, selector: str) -> str | None:
    selected = node.css_first(selector)
    if not selected:
        return None
    return normalize_space(selected.text()) or None


def field_text_selectolax(node, label: str) -> str | None:
    wanted = normalize_key(label)
    for label_node in node.css(".resLabel"):
        if normalize_key(label_node.text()) != wanted:
            continue
        value_node = next_sibling_with_class_selectolax(label_node, "resValue")
        if value_node:
            return normalize_space(value_node.text()) or None
    return None


def next_sibling_with_class_selectolax(node, class_name: str):
    sibling = node.next
    while sibling:
        classes = sibling.attributes.get("class", "").split()
        if class_name in classes:
            return sibling
        sibling = sibling.next
    return None


def parse_total_results_lxml(tree) -> int:
    values = tree.xpath('string(//*[@id="hdnTotalResultado"]/@value)')
    if values:
        return parse_total_value(values)
    return parse_total_results_regex(tree.text_content())


def text_first_lxml(node, xpath: str) -> str | None:
    selected = node.xpath(xpath)
    if not selected:
        return None
    return normalize_space(selected[0].text_content()) or None


def field_text_lxml(node, label: str) -> str | None:
    wanted = normalize_key(label)
    for label_node in node.xpath('.//*[contains(@class, "resLabel")]'):
        if normalize_key(label_node.text_content()) != wanted:
            continue
        sibling = label_node.getnext()
        while sibling is not None:
            classes = (sibling.get("class") or "").split()
            if "resValue" in classes:
                return normalize_space(sibling.text_content()) or None
            sibling = sibling.getnext()
    return None


def parse_beautifulsoup(name: str, soup: BeautifulSoup) -> ParserResult:
    docs = []
    for item in soup.select(".resultadoItem"):
        docs.append(
            ParsedDocument(
                id=string_attribute(item.get("id")).replace("resultado", ""),
                document_type=text_first_bs4(item, ".resValueTipoJurisprudencia"),
                process_number=text_first_bs4(item, ".numero-processo"),
                judging_body=field_text_bs4(item, "ORGAO JULGADOR"),
                decision_text=field_text_bs4(item, "DECISAO"),
                summary=field_text_bs4(item, "EMENTA"),
            )
        )
    return ParserResult(
        name=name,
        total_results=parse_total_results_bs4(soup),
        documents=docs,
    )


def parse_total_results_bs4(soup: BeautifulSoup) -> int:
    node = soup.select_one("#hdnTotalResultado")
    value = string_attribute(node.get("value")) if node else ""
    if value:
        return parse_total_value(value)
    return parse_total_results_regex(soup.get_text(" "))


def text_first_bs4(node, selector: str) -> str | None:
    selected = node.select_one(selector)
    if not selected:
        return None
    return normalize_space(selected.get_text(" ")) or None


def string_attribute(value: object) -> str:
    return value if isinstance(value, str) else ""


def field_text_bs4(node, label: str) -> str | None:
    wanted = normalize_key(label)
    for label_node in node.select(".resLabel"):
        if normalize_key(label_node.get_text(" ")) != wanted:
            continue
        sibling = label_node.find_next_sibling(class_="resValue")
        if sibling:
            return normalize_space(sibling.get_text(" ")) or None
    return None


def parse_total_results_pyquery(document) -> int:
    value = document("#hdnTotalResultado").attr("value")
    if value:
        return parse_total_value(value)
    return parse_total_results_regex(document.text())


def field_text_pyquery(item, label: str) -> str | None:
    wanted = normalize_key(label)
    for label_node in item(".resLabel").items():
        if normalize_key(label_node.text()) != wanted:
            continue
        sibling = label_node.next()
        while sibling:
            classes = (sibling.attr("class") or "").split()
            if "resValue" in classes:
                return normalize_space(sibling.text()) or None
            sibling = sibling.next()
    return None


def html_to_text(raw_html: str) -> str:
    parser = TextExtractor()
    parser.feed(unescape(raw_html))
    return normalize_space(parser.text())


def normalize_space(value: str | None) -> str:
    normalized = re.sub(r"\s+", " ", value or "").strip()
    return re.sub(r"\s+([.,;:!?])", r"\1", normalized)


def parse_total_value(value: str) -> int:
    digits = re.sub(r"\D", "", value)
    return int(digits) if digits else 0


def normalize_key(value: str | None) -> str:
    normalized = unicodedata.normalize("NFKD", value or "")
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    return normalize_space(ascii_text).upper()


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "head"}:
            self.skip_depth += 1
        elif tag in {"br", "p", "div", "tr", "li"} and not self.skip_depth:
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "head"} and self.skip_depth:
            self.skip_depth -= 1
        elif tag in {"p", "div", "tr", "li"} and not self.skip_depth:
            self.parts.append(" ")

    def handle_data(self, data: str) -> None:
        if not self.skip_depth:
            self.parts.append(data)

    def text(self) -> str:
        return "".join(self.parts)
