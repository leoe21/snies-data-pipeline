"""
Conexión a PostgreSQL y gestión del pool/contexto.
"""

import logging
from contextlib import contextmanager
from typing import Generator, Optional

from src.config import get_connection_string
from src.utils.logger import get_logger

logger = get_logger(__name__)

try:
    import psycopg2
    from psycopg2 import sql
    from psycopg2.extras import RealDictCursor
except ImportError:
    psycopg2 = None  # type: ignore
    sql = None  # type: ignore
    RealDictCursor = None  # type: ignore


def get_connection():
    """Crea una conexión a PostgreSQL. Requiere psycopg2 instalado."""
    if psycopg2 is None:
        raise ImportError("Se requiere psycopg2. Instale con: pip install psycopg2-binary")
    conn_str = get_connection_string()
    return psycopg2.connect(conn_str)


@contextmanager
def connection_context() -> Generator:
    """Context manager para usar una conexión con commit/rollback automático."""
    conn = None
    try:
        conn = get_connection()
        yield conn
        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        logger.exception("Error en conexión a base de datos: %s", e)
        raise
    finally:
        if conn:
            conn.close()


def ensure_table_get_resource_id(conn) -> None:
    """
    Crea la tabla get_resource_id si no existe.
    Columnas: href, title, download (integer default 0), add_date, update_date.
    """
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS get_resource_id (
                id SERIAL PRIMARY KEY,
                href TEXT NOT NULL UNIQUE,
                title TEXT,
                download INTEGER NOT NULL DEFAULT 0,
                add_date TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                update_date TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
        """)
    conn.commit()
    logger.info("Tabla get_resource_id verificada/creada.")


def ensure_table_resource_artifacts(conn) -> None:
    """
    Crea la tabla resource_artifacts si no existe.
    Se usa para control de conversión raw Excel -> staging CSV.
    """
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS resource_artifacts (
                id SERIAL PRIMARY KEY,
                dataset_type TEXT NOT NULL,
                year INTEGER,
                raw_path TEXT NOT NULL UNIQUE,
                raw_hash TEXT,
                csv_root TEXT,
                csv_converted INTEGER NOT NULL DEFAULT 0,
                add_date TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                update_date TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
    conn.commit()
    logger.info("Tabla resource_artifacts verificada/creada.")


def ensure_table_csv_load_artifacts(conn) -> None:
    """
    Crea tabla para controlar carga idempotente de CSVs staging -> Postgres.
    Clave: csv_path (ruta local) + csv_hash (para detectar cambios).
    """
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS csv_load_artifacts (
                id SERIAL PRIMARY KEY,
                dataset_type TEXT NOT NULL,
                csv_path TEXT NOT NULL UNIQUE,
                csv_hash TEXT,
                target_table TEXT NOT NULL,
                csv_loaded INTEGER NOT NULL DEFAULT 0,
                add_date TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                update_date TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
    conn.commit()
    logger.info("Tabla csv_load_artifacts verificada/creada.")
