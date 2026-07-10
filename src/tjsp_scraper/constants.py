from __future__ import annotations

from urllib.parse import urljoin


BASE_URL = "https://eproc1g.tjsp.jus.br/eproc/"
LIST_RESULTS_PATH = (
    "externo_controlador.php?acao=jurisprudencia@jurisprudencia/listar_resultados"
)
PAGINATION_PATH = (
    "externo_controlador.php?acao=jurisprudencia@jurisprudencia/ajax_paginar_resultado"
)

LIST_URL = urljoin(BASE_URL, LIST_RESULTS_PATH)
PAGE_URL = urljoin(BASE_URL, PAGINATION_PATH)

DEFAULT_DB_PATH = "data/tjsp_jurisprudencia.duckdb"
DEFAULT_DOCUMENT_TYPES = ("1", "2")
DEFAULT_ORIGINS = ("3", "4", "5")
DEFAULT_FIELD = "I"
DEFAULT_ORDER = "1"
DEFAULT_PAGE_SIZE = 100
DEFAULT_MAX_PAGES = 1
DEFAULT_TIMEOUT_SECONDS = 30.0
DEFAULT_RETRIES = 5
DEFAULT_RETRY_SLEEP_SECONDS = 2.0
DEFAULT_DATE_CHUNK_DAYS = 1

TJSP_RESULT_CAP = 1000

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126 Safari/537.36"
)

ACCEPT_HEADER = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"

ISO_8859_1 = "ISO-8859-1"
