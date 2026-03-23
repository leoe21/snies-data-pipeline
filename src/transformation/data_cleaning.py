"""
Limpieza de datos: nulos, duplicados, tipos y valores inconsistentes.
"""

import re
from typing import Optional

import pandas as pd

from src.utils.logger import get_logger

logger = get_logger(__name__)


def strip_string_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Convierte columnas de texto a string y aplica strip."""
    out = df.copy()
    for col in out.select_dtypes(include=["object"]).columns:
        out[col] = out[col].astype(str).str.strip()
        out[col] = out[col].replace({"nan": "", "None": ""})
    return out


def normalize_whitespace(df: pd.DataFrame) -> pd.DataFrame:
    """Normaliza espacios múltiples a uno solo en columnas de texto."""
    out = df.copy()
    for col in out.select_dtypes(include=["object"]).columns:
        out[col] = out[col].astype(str).str.replace(r"\s+", " ", regex=True)
    return out


def drop_empty_rows(df: pd.DataFrame, subset: Optional[list] = None) -> pd.DataFrame:
    """Elimina filas donde todas las columnas (o las de subset) están vacías."""
    if subset:
        return df.dropna(how="all", subset=subset)
    return df.dropna(how="all")


def drop_duplicate_rows(df: pd.DataFrame, subset: Optional[list] = None) -> pd.DataFrame:
    """Elimina filas duplicadas. subset opcional para columnas clave."""
    before = len(df)
    out = df.drop_duplicates(subset=subset, keep="first")
    if len(out) < before:
        logger.info("Eliminadas %d filas duplicadas.", before - len(out))
    return out


def clean_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Limpia nombres de columnas: espacios, caracteres raros, minúsculas opcionales."""
    out = df.copy()
    new_names = []
    for c in out.columns:
        name = str(c).strip()
        name = re.sub(r"\s+", "_", name)
        name = re.sub(r"[^\w\u00C0-\u024F_]", "", name, flags=re.UNICODE)
        if not name:
            name = f"col_{len(new_names)}"
        new_names.append(name.lower())
    out.columns = new_names
    return out


def clean_dataframe(
    df: pd.DataFrame,
    strip_strings: bool = True,
    normalize_ws: bool = True,
    drop_empty: bool = True,
    drop_dupes: bool = True,
    clean_columns: bool = True,
) -> pd.DataFrame:
    """
    Pipeline de limpieza básica aplicado al DataFrame.
    """
    if df.empty:
        return df
    if clean_columns:
        df = clean_column_names(df)
    if strip_strings:
        df = strip_string_columns(df)
    if normalize_ws:
        df = normalize_whitespace(df)
    if drop_empty:
        df = drop_empty_rows(df)
    if drop_dupes:
        df = drop_duplicate_rows(df)
    return df
