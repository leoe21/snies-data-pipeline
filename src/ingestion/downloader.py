"""
Descarga de archivos Excel con reintentos y pausas.
"""

import time
from pathlib import Path
from typing import Optional

import requests

from src.config import (
    REQUEST_HEADERS,
    DOWNLOAD_RETRIES,
    RETRY_BACKOFF_SECONDS,
    PAUSE_BETWEEN_REQUESTS_SECONDS,
    SNIES_BASE_DOMAIN,
    SNIES_BASE_DOWNLOAD_URL,
)
from src.ingestion.extract_links import build_download_url
from src.utils.logger import get_logger

logger = get_logger(__name__)


def download_file(
    url: str,
    dest_path: Path,
    headers: Optional[dict] = None,
    retries: int = DOWNLOAD_RETRIES,
    backoff: float = RETRY_BACKOFF_SECONDS,
) -> bool:
    """
    Descarga el contenido de url y lo guarda en dest_path.
    Reintenta hasta retries veces en caso de error. Retorna True si tuvo éxito.
    """
    headers = headers or REQUEST_HEADERS
    last_error: Optional[Exception] = None

    for attempt in range(1, retries + 1):
        try:
            time.sleep(PAUSE_BETWEEN_REQUESTS_SECONDS)
            logger.info("Descargando (intento %d/%d): %s", attempt, retries, url)
            response = requests.get(url, headers=headers, timeout=120, stream=True)
            response.raise_for_status()

            dest_path.parent.mkdir(parents=True, exist_ok=True)
            with open(dest_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)

            logger.info("Guardado: %s", dest_path)
            return True

        except requests.RequestException as e:
            last_error = e
            logger.warning("Intento %d fallido: %s", attempt, e)
            if attempt < retries:
                time.sleep(backoff)

    logger.error("Descarga fallida tras %d intentos: %s", retries, last_error)
    return False


def download_resource_by_href(
    href: str,
    dest_path: Path,
    base_domain: str = SNIES_BASE_DOMAIN,
    base_with_path: str = SNIES_BASE_DOWNLOAD_URL,
) -> bool:
    """
    Construye la URL a partir de href (relativo o absoluto) y descarga a dest_path.
    """
    url = build_download_url(href, base_domain, base_with_path)
    return download_file(url, dest_path)
