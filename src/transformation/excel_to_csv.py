"""
Conversión automatizada de Excels (raw) a CSV (staging).

- Recorre descargas/<dataset>/*.xls*
- Exporta 1 CSV por hoja a staging_csv/<dataset>/<basename>__<sheet_slug>.csv
- Controla idempotencia vía PostgreSQL (tabla resource_artifacts) usando hash del raw.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Optional

import pandas as pd

from src.config import STAGING_CSV_ROOT
from src.database import (
    connection_context,
    ensure_table_resource_artifacts,
    get_artifact_by_raw_path,
    upsert_artifact,
    mark_csv_converted,
)
from src.utils import ensure_staging_csv_dirs, list_downloaded_excel_files
from src.utils.logger import get_logger

logger = get_logger(__name__)


def _sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def _slugify(text: str) -> str:
    t = (text or "").strip().lower()
    t = t.replace("á", "a").replace("é", "e").replace("í", "i").replace("ó", "o").replace("ú", "u").replace("ñ", "n")
    t = re.sub(r"\s+", "_", t)
    t = re.sub(r"[^a-z0-9_]+", "", t)
    return t or "sheet"


def _infer_year_from_filename(path: Path) -> Optional[int]:
    m = re.match(r"^(20\d{2})_", path.stem)
    return int(m.group(1)) if m else None


def _excel_engine_for(path: Path) -> Optional[str]:
    suffix = path.suffix.lower()
    if suffix == ".xlsb":
        return "pyxlsb"
    if suffix in (".xlsx", ".xlsm", ".xltx", ".xltm"):
        return "openpyxl"
    # .xls (si aparece) podría requerir xlrd; dejamos a pandas decidir
    return None


def _open_excel_file(path: Path) -> pd.ExcelFile:
    """
    Abre un archivo Excel intentando el engine correcto.
    Algunos recursos del SNIES vienen como .xlsb pero pueden quedar guardados con extensión .xlsx;
    por eso intentamos fallback a pyxlsb si openpyxl falla.
    """
    engine = _excel_engine_for(path)
    if engine:
        try:
            return pd.ExcelFile(path, engine=engine)
        except Exception as e:
            # Fallback típico cuando el contenido no es xlsx válido
            msg = str(e).lower()
            if engine == "openpyxl" and ("no valid workbook part" in msg or "invalid" in msg):
                return pd.ExcelFile(path, engine="pyxlsb")
            raise
    # Dejar a pandas decidir; si falla, intentar pyxlsb como último recurso
    try:
        return pd.ExcelFile(path)
    except Exception:
        return pd.ExcelFile(path, engine="pyxlsb")


def convert_excel_to_csvs(raw_excel_path: Path, dataset_type: str) -> list[Path]:
    """
    Convierte un Excel a 1+ CSVs (uno por hoja).
    Retorna las rutas de CSV generadas.
    """
    ensure_staging_csv_dirs()

    xl = _open_excel_file(raw_excel_path)

    out_paths: list[Path] = []
    base_name = raw_excel_path.stem  # ej: 2024_docentes
    dataset_dir = STAGING_CSV_ROOT / dataset_type
    dataset_dir.mkdir(parents=True, exist_ok=True)

    for sheet_name in xl.sheet_names:
        sheet_slug = _slugify(str(sheet_name))
        out_path = dataset_dir / f"{base_name}__{sheet_slug}.csv"
        df = pd.read_excel(xl, sheet_name=sheet_name)

        # Guardar CSV (staging)
        df.to_csv(out_path, index=False, encoding="utf-8")
        out_paths.append(out_path)
        logger.info("Staging CSV generado: %s", out_path)

    return out_paths


def run_csv_staging(force: bool = False) -> None:
    """
    Recorre todos los Excels descargados y genera staging CSV si:
    - No existe registro en BD, o
    - Hash cambió, o
    - csv_converted = 0, o
    - force=True
    """
    ensure_staging_csv_dirs()
    raw_files = list_downloaded_excel_files()
    if not raw_files:
        logger.warning("No se encontraron Excels en descargas/. Ejecute primero run_ingestion.py")
        return

    with connection_context() as conn:
        ensure_table_resource_artifacts(conn)

        converted = 0
        skipped = 0
        failed = 0

        for raw_path in raw_files:
            dataset_type = raw_path.parent.name
            year = _infer_year_from_filename(raw_path)
            raw_path_str = str(raw_path)

            try:
                raw_hash = _sha256_file(raw_path)
                existing = get_artifact_by_raw_path(conn, raw_path_str)

                if existing is None:
                    upsert_artifact(
                        conn,
                        dataset_type=dataset_type,
                        year=year,
                        raw_path=raw_path_str,
                        raw_hash=raw_hash,
                        csv_root=str(STAGING_CSV_ROOT / dataset_type),
                        csv_converted=0,
                    )
                    existing = get_artifact_by_raw_path(conn, raw_path_str)

                if not force:
                    if existing and existing.get("csv_converted", 0) == 1 and existing.get("raw_hash") == raw_hash:
                        skipped += 1
                        continue

                convert_excel_to_csvs(raw_path, dataset_type=dataset_type)
                mark_csv_converted(conn, raw_path_str, raw_hash=raw_hash, csv_root=str(STAGING_CSV_ROOT / dataset_type))
                converted += 1

            except Exception as e:
                failed += 1
                logger.exception("Fallo convirtiendo %s: %s", raw_path, e)

        logger.info("CSV staging finalizado. Convertidos=%d, Omitidos=%d, Fallidos=%d", converted, skipped, failed)

