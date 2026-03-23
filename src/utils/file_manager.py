"""
Gestión de carpetas de descarga y rutas de archivos.
"""

from pathlib import Path
from typing import Optional

from src.config import DESCARGAS_ROOT, STAGING_CSV_ROOT, SUBCARPETAS
from src.utils.logger import get_logger

logger = get_logger(__name__)


def ensure_download_dirs() -> None:
    """Crea la estructura descargas/ y todas las subcarpetas si no existen."""
    DESCARGAS_ROOT.mkdir(parents=True, exist_ok=True)
    for sub in SUBCARPETAS:
        path = DESCARGAS_ROOT / sub
        path.mkdir(parents=True, exist_ok=True)
    logger.info("Estructura de carpetas de descarga verificada: %s", DESCARGAS_ROOT)


def ensure_staging_csv_dirs() -> None:
    """Crea la carpeta staging_csv/ y subcarpetas por dataset (según SUBCARPETAS)."""
    STAGING_CSV_ROOT.mkdir(parents=True, exist_ok=True)
    for sub in SUBCARPETAS:
        path = STAGING_CSV_ROOT / sub
        path.mkdir(parents=True, exist_ok=True)
    logger.info("Estructura de carpetas staging CSV verificada: %s", STAGING_CSV_ROOT)


def get_download_path(subfolder: str, filename: str) -> Path:
    """
    Devuelve la ruta completa donde guardar un archivo.
    subfolder debe ser uno de SUBCARPETAS (ej: 'docentes').
    """
    if subfolder not in SUBCARPETAS:
        logger.warning("Subcarpeta no reconocida '%s', se usará tal cual", subfolder)
    target_dir = DESCARGAS_ROOT / subfolder
    target_dir.mkdir(parents=True, exist_ok=True)
    return target_dir / filename


def list_downloaded_excel_files(subfolder: Optional[str] = None) -> list[Path]:
    """
    Lista archivos Excel en descargas (.xlsx, .xlsb, .xls). Si subfolder es None, recorre todas las subcarpetas.
    """
    if subfolder:
        base = DESCARGAS_ROOT / subfolder
        if not base.is_dir():
            return []
        files: list[Path] = []
        files.extend(base.glob("*.xlsx"))
        files.extend(base.glob("*.xlsb"))
        files.extend(base.glob("*.xls"))
        return sorted(files)
    files = []
    for sub in SUBCARPETAS:
        folder = DESCARGAS_ROOT / sub
        if folder.is_dir():
            files.extend(folder.glob("*.xlsx"))
            files.extend(folder.glob("*.xlsb"))
            files.extend(folder.glob("*.xls"))
    return sorted(files)


def list_staging_csv_files(subfolder: Optional[str] = None) -> list[Path]:
    """Lista archivos CSV generados en staging_csv/."""
    if subfolder:
        base = STAGING_CSV_ROOT / subfolder
        if not base.is_dir():
            return []
        return sorted(base.glob("*.csv"))
    files: list[Path] = []
    for sub in SUBCARPETAS:
        folder = STAGING_CSV_ROOT / sub
        if folder.is_dir():
            files.extend(folder.glob("*.csv"))
    return sorted(files)
