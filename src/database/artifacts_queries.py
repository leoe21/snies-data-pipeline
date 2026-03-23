"""
Consultas para tabla resource_artifacts (estado de staging CSV).
"""

from __future__ import annotations

from typing import Optional

try:
    from psycopg2.extras import RealDictCursor
except ImportError:
    RealDictCursor = None  # type: ignore


def get_artifact_by_raw_path(conn, raw_path: str) -> Optional[dict]:
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            SELECT
                id, dataset_type, year, raw_path, raw_hash, csv_root, csv_converted, add_date, update_date
            FROM resource_artifacts
            WHERE raw_path = %s;
            """,
            (raw_path,),
        )
        return cur.fetchone()


def upsert_artifact(
    conn,
    dataset_type: str,
    year: Optional[int],
    raw_path: str,
    raw_hash: Optional[str],
    csv_root: Optional[str],
    csv_converted: int,
) -> None:
    """
    Inserta o actualiza el estado del artefacto por raw_path.
    """
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO resource_artifacts (dataset_type, year, raw_path, raw_hash, csv_root, csv_converted)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (raw_path) DO UPDATE SET
                dataset_type = EXCLUDED.dataset_type,
                year = EXCLUDED.year,
                raw_hash = EXCLUDED.raw_hash,
                csv_root = EXCLUDED.csv_root,
                csv_converted = EXCLUDED.csv_converted,
                update_date = CURRENT_TIMESTAMP;
            """,
            (dataset_type, year, raw_path, raw_hash, csv_root, int(csv_converted)),
        )
    conn.commit()


def mark_csv_converted(conn, raw_path: str, raw_hash: str, csv_root: str) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE resource_artifacts
            SET csv_converted = 1,
                raw_hash = %s,
                csv_root = %s,
                update_date = CURRENT_TIMESTAMP
            WHERE raw_path = %s;
            """,
            (raw_hash, csv_root, raw_path),
        )
    conn.commit()

