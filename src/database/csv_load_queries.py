"""
Consultas para controlar carga idempotente de CSVs a Postgres.
"""

from __future__ import annotations

from typing import Optional

try:
    from psycopg2.extras import RealDictCursor
except ImportError:
    RealDictCursor = None  # type: ignore


def get_csv_load_artifact(conn, csv_path: str) -> Optional[dict]:
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            """
            SELECT id, dataset_type, csv_path, csv_hash, target_table, csv_loaded, add_date, update_date
            FROM csv_load_artifacts
            WHERE csv_path = %s;
            """,
            (csv_path,),
        )
        return cur.fetchone()


def upsert_csv_load_artifact(
    conn,
    *,
    dataset_type: str,
    csv_path: str,
    csv_hash: str,
    target_table: str,
    csv_loaded: int,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO csv_load_artifacts (dataset_type, csv_path, csv_hash, target_table, csv_loaded)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (csv_path) DO UPDATE SET
                dataset_type = EXCLUDED.dataset_type,
                csv_hash = EXCLUDED.csv_hash,
                target_table = EXCLUDED.target_table,
                csv_loaded = EXCLUDED.csv_loaded,
                update_date = CURRENT_TIMESTAMP;
            """,
            (dataset_type, csv_path, csv_hash, target_table, int(csv_loaded)),
        )
    conn.commit()

