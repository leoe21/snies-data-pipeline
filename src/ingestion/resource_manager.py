"""
Orquestación: extracción de enlaces, consulta a BD y descarga según estado.
"""

from typing import List, Dict, Any

from src.database import (
    connection_context,
    ensure_table_get_resource_id,
    insert_resource_if_not_exists,
    should_download,
    mark_as_downloaded,
)
from src.ingestion.extract_links import extract_links_from_portal
from src.ingestion.downloader import download_resource_by_href
from src.utils import ensure_download_dirs, get_download_path, build_filename, title_to_folder
from src.utils.logger import get_logger

logger = get_logger(__name__)


def run_ingestion() -> None:
    """
    Flujo completo de ingesta:
    1. Extraer href y title del portal
    2. Para cada recurso: si no existe en BD, insertar con download=0
    3. Para cada recurso con download=0: descargar, guardar en carpeta, marcar download=1
    4. Si download=1, no hacer nada
    """
    ensure_download_dirs()

    with connection_context() as conn:
        ensure_table_get_resource_id(conn)

        links = extract_links_from_portal()
        if not links:
            logger.warning("No se encontraron enlaces en el portal.")
            return

        for item in links:
            href = item.get("href", "").strip()
            title = item.get("title", "sin_titulo")
            if not href:
                continue

            # Insertar si no existe (download=0)
            insert_resource_if_not_exists(conn, href, title)

            if not should_download(conn, href):
                logger.debug("Recurso ya descargado, omitiendo: %s", href)
                continue

            folder = title_to_folder(title)
            # Inferir extensión real desde href (SNIES entrega a veces .xlsb)
            ext = href.split("?")[0].split("#")[0].rsplit(".", 1)[-1].lower() if "." in href else "xlsx"
            if ext not in ("xlsx", "xlsb", "xls"):
                ext = "xlsx"
            filename = build_filename(title, extension=ext)
            if not folder or not filename:
                logger.warning("No se pudo mapear título a carpeta/archivo: '%s'", title)
                continue

            dest_path = get_download_path(folder, filename)
            if dest_path.exists():
                logger.info("Archivo ya existe localmente, marcando como descargado: %s", dest_path)
                mark_as_downloaded(conn, href)
                continue

            success = download_resource_by_href(href, dest_path)
            if success:
                mark_as_downloaded(conn, href)
            else:
                logger.error("No se pudo descargar: %s", href)

    logger.info("Proceso de ingesta finalizado.")
