"""
Estandarización de nombres de columnas y homogeneización de títulos/tipos.
"""

import re
from pathlib import Path
from typing import Optional

import pandas as pd

from src.utils.logger import get_logger

logger = get_logger(__name__)


# Mapeo de nombres comunes en SNIES a nombres estándar (snake_case)
COLUMN_ALIASES = {
    "codigo_institución": "codigo_institucion",
    "código_institución": "codigo_institucion",
    "nombre_institución": "nombre_institucion",
    "codigo_snies": "codigo_snies",
    "nombre_programa": "nombre_programa",
    "año": "anio",
    "año_graduacion": "anio_graduacion",
    "departamento": "departamento",
    "ciudad": "ciudad",
    "nivel_academico": "nivel_academico",
    "nivel_académico": "nivel_academico",
    "metodo": "metodo",
    "método": "metodo",
    "sexo": "sexo",
    "total": "total",
    "cantidad": "cantidad",
    "numero": "numero",
    "número": "numero",
}


def standardize_column_names(df: pd.DataFrame, aliases: Optional[dict] = None) -> pd.DataFrame:
    """
    Aplica mapeo de alias a nombres estándar y asegura snake_case sin acentos en clave.
    """
    out = df.copy()
    aliases = aliases or COLUMN_ALIASES
    new_columns = []
    for c in out.columns:
        key = str(c).lower().strip()
        key = re.sub(r"\s+", "_", key)
        key = key.replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u")
        key = re.sub(r"[^\w_]", "", key)
        new_columns.append(aliases.get(key, key) if key else c)
    out.columns = new_columns
    return out


def infer_and_convert_types(df: pd.DataFrame) -> pd.DataFrame:
    """
    Intenta convertir columnas numéricas a int/float y fechas a datetime.
    """
    out = df.copy()
    for col in out.columns:
        if out[col].dtype == object:
            # Intentar numérico
            try:
                pd.to_numeric(out[col], errors="raise")
                out[col] = pd.to_numeric(out[col], errors="coerce")
            except (TypeError, ValueError):
                pass
            # Intentar fecha
            if out[col].dtype == object:
                try:
                    out[col] = pd.to_datetime(out[col], errors="coerce")
                except (TypeError, ValueError):
                    pass
    return out


def standardize_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Estandarización completa: nombres de columnas y tipos.
    """
    if df.empty:
        return df
    df = standardize_column_names(df)
    df = infer_and_convert_types(df)
    return df


def dataset_type_from_path(file_path: Path) -> str:
    """
    Extrae el tipo de dataset de la ruta para nombrar la tabla destino.
    Ej: descargas/docentes/2024_docentes.xlsx -> docentes
    """
    parent = file_path.parent.name
    return parent
