"""
Extracción de enlaces (href, title) del portal SNIES.
"""

import time
from typing import List, Dict, Any

import requests
from bs4 import BeautifulSoup

from src.config import SNIES_PORTAL_URL, REQUEST_HEADERS, PAUSE_BETWEEN_REQUESTS_SECONDS
from src.utils.logger import get_logger

logger = get_logger(__name__)


def extract_links_from_portal(
    url: str = SNIES_PORTAL_URL,
    href_contains: str = "articles-",
    headers: dict | None = None,
) -> List[Dict[str, Any]]:
    """
    Obtiene la página del portal, parsea el HTML y extrae href y title
    de los enlaces cuyo href contiene 'articles-'.
    """
    headers = headers or REQUEST_HEADERS
    data: List[Dict[str, Any]] = []

    try:
        logger.info("Solicitando página del portal: %s", url)
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        time.sleep(PAUSE_BETWEEN_REQUESTS_SECONDS)
    except requests.RequestException as e:
        logger.exception("Error al obtener el portal SNIES: %s", e)
        raise

    soup = BeautifulSoup(response.text, "html.parser")

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href_contains not in href:
            continue
        title = a.get("title") or "sin_titulo"
        if isinstance(title, str):
            title = title.strip()
        data.append({"href": href, "title": title})

    logger.info("Encontrados %d enlaces de recursos en el portal.", len(data))
    return data


def build_download_url(
    href: str,
    base_domain: str = "https://snies.mineducacion.gov.co",
    base_with_path: str = "https://snies.mineducacion.gov.co/1778",
) -> str:
    """
    Construye la URL absoluta para descargar el recurso.
    - Si href es absoluta (http/https), se devuelve tal cual.
    - Si href empieza con / (ej: /1778/articles-...), se usa base_domain + href.
    - Si no, se usa base_with_path + / + href (ej: articles-123).
    """
    href = href.strip()
    if href.startswith("http://") or href.startswith("https://"):
        return href
    if href.startswith("/"):
        return base_domain.rstrip("/") + href
    return base_with_path.rstrip("/") + "/" + href
