"""
Lectura de archivos Excel descargados (pandas + openpyxl).
"""

from pathlib import Path
from typing import Any, List, Optional

import pandas as pd

from src.utils.logger import get_logger

logger = get_logger(__name__)


def read_excel_sheet(
    path: Path,
    sheet_name: Optional[str | int] = 0,
    header: Optional[int] = 0,
) -> pd.DataFrame:
    """
    Lee una hoja de un archivo Excel.
    Por defecto usa la primera hoja y la primera fila como encabezado.
    """
    try:
        df = pd.read_excel(path, sheet_name=sheet_name, header=header, engine="openpyxl")
        logger.info("Leídas %d filas de %s (hoja %s)", len(df), path.name, sheet_name)
        return df
    except Exception as e:
        logger.exception("Error leyendo Excel %s: %s", path, e)
        raise


def read_excel_all_sheets(path: Path, header: Optional[int] = 0) -> dict[str, pd.DataFrame]:
    """
    Lee todas las hojas del Excel y devuelve un diccionario {nombre_hoja: DataFrame}.
    """
    try:
        xl = pd.ExcelFile(path, engine="openpyxl")
        result = {}
        for name in xl.sheet_names:
            result[name] = pd.read_excel(xl, sheet_name=name, header=header)
            logger.debug("Hoja '%s': %d filas", name, len(result[name]))
        return result
    except Exception as e:
        logger.exception("Error leyendo Excel %s: %s", path, e)
        raise


def get_first_sheet_name(path: Path) -> str:
    """Devuelve el nombre de la primera hoja."""
    xl = pd.ExcelFile(path, engine="openpyxl")
    return xl.sheet_names[0] if xl.sheet_names else ""
