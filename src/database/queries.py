"""
Consultas para la tabla get_resource_id (control de descargas).
"""

from typing import Optional

try:
    from psycopg2.extras import RealDictCursor
except ImportError:
    RealDictCursor = None  # type: ignore


def insert_resource_if_not_exists(conn, href: str, title: str) -> bool:
    """
    Inserta un recurso (href, title) con download=0 si no existe.
    Retorna True si se insertó, False si ya existía.
    """
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO get_resource_id (href, title, download)
            VALUES (%s, %s, 0)
            ON CONFLICT (href) DO NOTHING
            RETURNING id;
            """,
            (href, title),
        )
        row = cur.fetchone()
    return row is not None


def get_resource_by_href(conn, href: str) -> Optional[dict]:
    """Obtiene el registro del recurso por href. None si no existe."""
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            "SELECT href, title, download, add_date, update_date FROM get_resource_id WHERE href = %s;",
            (href,),
        )
        return cur.fetchone()


def should_download(conn, href: str) -> bool:
    """
    True si el recurso no existe o existe con download=0 (pendiente de descarga).
    """
    row = get_resource_by_href(conn, href)
    if row is None:
        return True
    return row.get("download", 0) == 0


def mark_as_downloaded(conn, href: str) -> None:
    """Actualiza download=1 y update_date para el recurso dado."""
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE get_resource_id
            SET download = 1, update_date = CURRENT_TIMESTAMP
            WHERE href = %s;
            """,
            (href,),
        )
    conn.commit()
