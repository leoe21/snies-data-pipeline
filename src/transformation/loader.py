"""
Carga de DataFrames transformados a PostgreSQL.
"""

from pathlib import Path
from typing import Optional

import pandas as pd

from src.config import get_connection_string
from src.utils.logger import get_logger

logger = get_logger(__name__)


def table_name_from_dataset_type(dataset_type: str) -> str:
    """
    Nombre de tabla analítica: prefijo snies_ + tipo (ej: docentes -> snies_docentes).
    """
    safe = "".join(c if c.isalnum() or c == "_" else "_" for c in dataset_type.strip().lower())
    return f"snies_{safe}"


def load_dataframe_to_postgres(
    df: pd.DataFrame,
    table_name: str,
    if_exists: str = "replace",
    schema: Optional[str] = None,
) -> int:
    """
    Carga un DataFrame en una tabla PostgreSQL usando SQLAlchemy (pandas to_sql).
    if_exists: 'replace' (recrea tabla), 'append', 'fail'.
    Retorna el número de filas.
    """
    if df.empty:
        logger.warning("DataFrame vacío, no se carga en %s", table_name)
        return 0

    try:
        from sqlalchemy import create_engine
    except ImportError:
        logger.error("Se requiere sqlalchemy para cargar a PostgreSQL. pip install sqlalchemy psycopg2-binary")
        raise

    conn_str = get_connection_string()
    # pandas to_sql espera URL de SQLAlchemy
    if conn_str.startswith("postgresql://"):
        pass
    else:
        conn_str = conn_str.replace("postgresql://", "postgresql://", 1)

    engine = create_engine(conn_str)
    n = len(df)
    df.to_sql(table_name, engine, if_exists=if_exists, index=False, schema=schema, method="multi", chunksize=1000)
    logger.info("Cargadas %d filas en tabla %s", n, table_name)
    return n
