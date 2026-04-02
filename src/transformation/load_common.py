from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Optional

import pandas as pd


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def infer_year_from_filename(name: str) -> Optional[int]:
    m = re.match(r"^(20\d{2})_", name)
    return int(m.group(1)) if m else None


def table_exists(conn, table_name: str) -> bool:
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass(%s);", (table_name,))
        row = cur.fetchone()
        return row[0] is not None if row else False


def has_loaded_artifacts(conn, dataset_type: str) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT 1
            FROM csv_load_artifacts
            WHERE dataset_type = %s AND csv_loaded = 1
            LIMIT 1
            """,
            (dataset_type,),
        )
        return cur.fetchone() is not None


def apply_min_year_filter(df: pd.DataFrame, min_year: int) -> pd.DataFrame:
    if "ano" not in df.columns:
        return df
    ano_num = pd.to_numeric(df["ano"], errors="coerce")
    return df[ano_num >= float(min_year)].copy()


def quality_null_rates(df: pd.DataFrame, cols: list[str]) -> dict[str, float]:
    if df.empty:
        return {c: 1.0 for c in cols}
    out: dict[str, float] = {}
    n = len(df)
    for c in cols:
        if c not in df.columns:
            out[c] = 1.0
        else:
            out[c] = float(df[c].isna().sum()) / float(n)
    return out
