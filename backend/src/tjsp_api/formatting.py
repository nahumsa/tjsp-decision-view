from __future__ import annotations

import re
import unicodedata
from typing import Any


SECTION_PATTERN = re.compile(
    r"\s+(I|II|III|IV|V)\.\s+"
    r"(CASO EM EXAME|QUESTÃO EM DISCUSSÃO|RAZÕES DE DECIDIR|DISPOSITIVO)\s*",
    re.IGNORECASE,
)
HEADING_PATTERN = re.compile(
    r"(?:^|(?<!I\.)(?<!II\.)(?<!III\.)(?<!IV\.)(?<!V\.)(?<!DO)\s+)"
    r"(RELATÓRIO|FUNDAMENTAÇÃO|VOTO|DISPOSITIVO|ACÓRDÃO)"
    r"(?=\s*[:\n]|\s+[A-ZÀ-ÖØ-Þ])\s*:?"
)
DECISION_HEADING_PATTERN = re.compile(
    r"(?:^|\s+)(DECISÃO)(?=\s*[:\n])\s*:?"
)
NUMBERED_PARAGRAPH_PATTERN = re.compile(
    r"\s+(\d{1,2})\.\s+(?=[A-ZÀ-ÖØ-Þ])"
)
SENTENCE_PATTERN = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Þ])")
MARKDOWN_SECTION_PATTERN = re.compile(r"^##\s+(.+)$", re.MULTILINE)


def legal_text_to_markdown(value: object) -> str:
    if value is None or not str(value).strip():
        return "_Inteiro teor indisponível._"

    text = re.sub(
        r"[ \t]+\n",
        "\n",
        str(value).replace("\r\n", "\n").replace("\r", "\n"),
    ).strip()
    text = SECTION_PATTERN.sub(
        lambda match: f"\n\n## {match.group(1).upper()}. {match.group(2).upper()}\n\n",
        text,
    )
    text = HEADING_PATTERN.sub(
        lambda match: f"\n\n## {match.group(1).upper()}\n\n", text
    )
    text = DECISION_HEADING_PATTERN.sub(
        lambda match: f"\n\n## {match.group(1).upper()}\n\n", text
    )
    text = NUMBERED_PARAGRAPH_PATTERN.sub(r"\n\n**\1.** ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    blocks: list[str] = []
    for block in text.split("\n\n"):
        if block.startswith("## ") or len(block) <= 700:
            blocks.append(block)
            continue
        sentences = SENTENCE_PATTERN.split(block)
        blocks.extend(
            " ".join(sentences[index : index + 3])
            for index in range(0, len(sentences), 3)
        )
    return "\n\n".join(block for block in blocks if block.strip())


def format_legal_document(value: object) -> dict[str, Any]:
    markdown = legal_text_to_markdown(value)
    matches = list(MARKDOWN_SECTION_PATTERN.finditer(markdown))
    header = markdown[: matches[0].start()].strip() if matches else ""
    sections: list[dict[str, str]] = []

    if not matches:
        sections.append({"id": "inteiro-teor", "title": "Inteiro teor", "markdown": markdown})
    else:
        for index, match in enumerate(matches):
            end = matches[index + 1].start() if index + 1 < len(matches) else len(markdown)
            title = match.group(1).strip()
            body = markdown[match.end() : end].strip()
            sections.append(
                {"id": section_slug(title, index), "title": title, "markdown": body}
            )

    content_markdown = "\n\n".join(
        f"## {section['title']}\n\n{section['markdown']}" for section in sections
    )
    return {
        "content_markdown": content_markdown,
        "document_header": header or None,
        "sections": sections,
    }


def section_slug(title: str, index: int) -> str:
    normalized = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")
    return f"{slug or 'secao'}-{index + 1}"
