"""
Carga unificada de MATRICULADOS a PostgreSQL (tabla snies_matriculados).

Requisitos:
- Fuente: staging_csv/estudiantes_matriculados/*.csv
- Ignora: prefijo 2013_ y archivos con '__indice' (no-datos)
- Canónico: esquema del contrato más reciente disponible (contracts/<year>/matriculados.json)
- Renombres: usando mappings (2020_to_<canonical>, 2023_to_<canonical>)
- Idempotencia: csv_load_artifacts (csv_path + csv_hash + csv_loaded)
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Optional

import pandas as pd

from src.database import connection_context, ensure_table_csv_load_artifacts
from src.database.csv_load_queries import get_csv_load_artifact, upsert_csv_load_artifact
from src.transformation.csv_reader import read_staging_csv
from src.transformation.metadata_contracts import canonicalize_field_name
from src.transformation.loader import load_dataframe_to_postgres
from src.utils.logger import get_logger
from src.config import PROJECT_ROOT, SNIES_MIN_YEAR_TO_LOAD

logger = get_logger(__name__)

STAGING_DIR = PROJECT_ROOT / "staging_csv" / "estudiantes_matriculados"
CONTRACTS_ROOT = PROJECT_ROOT / "contracts"
MAPPINGS_ROOT = PROJECT_ROOT / "mappings" / "matriculados"

TARGET_TABLE = "snies_matriculados"
NULL_RATE_WARN_THRESHOLD = 0.20

# Homologación explícita para encabezados legacy (sobre todo 2014-2019).
# Key y value van normalizados por _norm_col().
LEGACY_SYNONYMS_TO_CANONICAL: dict[str, str] = {
    "id_sector": "id_sector_ies",
    "id_caracter": "id_caracter_ies",
    "id_nivel": "id_nivel_academico",
    "id_nivel_formacion": "id_nivel_de_formacion",
    "id_metodologia": "id_modalidad",
    "metodologia": "modalidad",
    "id_genero": "id_sexo",
    "genero": "sexo",
    "codigo_del_municipio": "codigo_del_municipio_ies",
    "id_area_de_conocimiento": "id_area",
}

CRITICAL_COLUMNS = [
    "codigo_de_la_institucion",
    "id_sector_ies",
    "id_caracter_ies",
    "id_sexo",
    "matriculados",
]


def _sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def _infer_year_from_filename(name: str) -> Optional[int]:
    m = re.match(r"^(20\d{2})_", name)
    return int(m.group(1)) if m else None


def _find_latest_contract_year() -> int:
    """
    Busca el mayor <year> con contracts/<year>/matriculados.json.
    """
    years: list[int] = []
    for p in CONTRACTS_ROOT.iterdir():
        if not p.is_dir():
            continue
        try:
            y = int(p.name)
        except ValueError:
            continue
        contract_path = p / "matriculados.json"
        if contract_path.exists():
            years.append(y)
    if not years:
        raise FileNotFoundError("No existe contracts/<year>/matriculados.json")
    return max(years)


def _norm_col(name: str) -> str:
    return canonicalize_field_name(str(name).replace("\n", " ").replace("\r", " "))


def _load_contract(canonical_year: int) -> tuple[list[str], dict[str, str]]:
    contract_path = CONTRACTS_ROOT / str(canonical_year) / "matriculados.json"
    data = json.loads(contract_path.read_text(encoding="utf-8"))
    fields = data.get("fields", [])
    ordered_cols = [f["canonical_name"] for f in fields if f.get("canonical_name")]
    raw_to_canon: dict[str, str] = {}
    for f in fields:
        canon = f.get("canonical_name")
        if not canon:
            continue
        raw_name = f.get("raw_name")
        if raw_name:
            raw_to_canon[_norm_col(raw_name)] = canon
        for var in f.get("raw_variants", []) or []:
            raw_to_canon[_norm_col(var)] = canon
    return ordered_cols, raw_to_canon


def _load_mapping(old_year: int, canonical_year: int) -> dict[str, str]:
    map_path = MAPPINGS_ROOT / f"{old_year}_to_{canonical_year}.json"
    if not map_path.exists():
        raise FileNotFoundError(f"Falta mapping: {map_path}")
    data = json.loads(map_path.read_text(encoding="utf-8"))
    return data.get("mapping", {})


def _coalesce_duplicate_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Si múltiples columnas terminan con el mismo nombre canónico, consolida
    tomando el primer valor no nulo por fila.
    """
    dup_cols = list(dict.fromkeys(df.columns[df.columns.duplicated()].tolist()))
    if not dup_cols:
        return df

    for col in dup_cols:
        same = df.loc[:, df.columns == col]
        df[col] = same.bfill(axis=1).iloc[:, 0]
    return df.loc[:, ~df.columns.duplicated()]


def _canonicalize_df(
    df: pd.DataFrame,
    *,
    file_year: int,
    mapping_legacy_to_raw_canon: dict[str, str],
    raw2024_to_canonical_cols: dict[str, str],
    ordered_canonical_columns: list[str],
) -> tuple[pd.DataFrame, list[str]]:
    # 0) limpiar columnas crudas (saltos de línea/espacios)
    cleaned = {c: str(c).replace("\n", " ").replace("\r", " ").strip() for c in df.columns}
    df = df.rename(columns=cleaned)

    # 1) renombrar legacy -> raw canónico (normalizado)
    mapping_norm = {_norm_col(k): v for k, v in mapping_legacy_to_raw_canon.items()}
    ordered_set = set(ordered_canonical_columns)
    unmapped_source_columns: list[str] = []
    rename_legacy_to_raw = {}
    for c in df.columns:
        key = _norm_col(c)
        if key in mapping_norm:
            rename_legacy_to_raw[c] = mapping_norm[key]
    if rename_legacy_to_raw:
        df = df.rename(columns=rename_legacy_to_raw)

    # 2) renombrar raw canónico/variantes -> canonical_name (normalizado)
    rename_raw_to_canon = {}
    for c in df.columns:
        key = _norm_col(c)
        if key in raw2024_to_canonical_cols:
            rename_raw_to_canon[c] = raw2024_to_canonical_cols[key]
        elif file_year <= 2022 and key in LEGACY_SYNONYMS_TO_CANONICAL:
            # Regla explícita para formatos legacy/mixtos que aún aparecen hasta 2022.
            rename_raw_to_canon[c] = LEGACY_SYNONYMS_TO_CANONICAL[key]
        else:
            # fallback controlado: sólo aceptar columnas que existan en contrato.
            canon = _norm_col(c)
            # En años viejos aparece "matriculados 2014/2015/..." y debe mapear a "matriculados".
            if canon.startswith("matriculados"):
                canon = "matriculados"
            if canon and canon != "nan" and canon in ordered_set:
                rename_raw_to_canon[c] = canon
            else:
                unmapped_source_columns.append(str(c))
    df = df.rename(columns=rename_raw_to_canon)
    df = _coalesce_duplicate_columns(df)

    # 3) asegurar columnas del contrato (estricto)
    for col in ordered_canonical_columns:
        if col not in df.columns:
            df[col] = pd.NA

    df = df[ordered_canonical_columns]
    # Remover filas vacías/no-dato que a veces quedan por ruido de parseo.
    if "ano" in df.columns:
        df = df[df["ano"].notna()]
    return df, sorted(set(unmapped_source_columns))


def _quality_null_rates(df: pd.DataFrame, cols: list[str]) -> dict[str, float]:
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


def _apply_min_year_filter(df: pd.DataFrame, min_year: int) -> pd.DataFrame:
    if "ano" not in df.columns:
        return df
    ano_num = pd.to_numeric(df["ano"], errors="coerce")
    return df[ano_num >= float(min_year)].copy()


def _table_exists(conn, table_name: str) -> bool:
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass(%s);", (table_name,))
        row = cur.fetchone()
        return row[0] is not None if row else False


def _has_loaded_artifacts(conn, dataset_type: str) -> bool:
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


def load_matriculados_unified_to_db() -> int:
    canonical_year = _find_latest_contract_year()
    ordered_cols, raw_to_canon = _load_contract(canonical_year)

    # Para MATRICULADOS usamos 2020/2023 como pivotes (por cobertura de metadatos disponibles).
    mapping_2020 = _load_mapping(2020, canonical_year)
    mapping_2023 = _load_mapping(2023, canonical_year)

    loaded_files = 0

    with connection_context() as conn:
        ensure_table_csv_load_artifacts(conn)

        table_already_exists = _table_exists(conn, TARGET_TABLE)
        has_loaded_artifacts = _has_loaded_artifacts(conn, "estudiantes_matriculados")
        must_replace_first_write = not has_loaded_artifacts

        for csv_path in sorted(STAGING_DIR.glob("*.csv")):
            name = csv_path.name

            if name.startswith("2013_"):
                continue
            if "__indice" in name:
                continue

            file_year = _infer_year_from_filename(name)
            if file_year is None:
                logger.warning("No se pudo inferir año desde %s, se omite", name)
                continue

            csv_hash = _sha256_file(csv_path)
            existing = get_csv_load_artifact(conn, str(csv_path))
            if existing and int(existing.get("csv_loaded", 0)) == 1 and existing.get("csv_hash") == csv_hash:
                logger.info("CSV ya cargado (skip): %s", name)
                continue

            df = read_staging_csv(csv_path, dtype=str)
            mapping = mapping_2023 if file_year >= 2023 else mapping_2020

            df_canon, unmapped = _canonicalize_df(
                df,
                file_year=file_year,
                mapping_legacy_to_raw_canon=mapping,
                raw2024_to_canonical_cols=raw_to_canon,
                ordered_canonical_columns=ordered_cols,
            )
            before_rows = len(df_canon)
            df_canon = _apply_min_year_filter(df_canon, SNIES_MIN_YEAR_TO_LOAD)
            if before_rows != len(df_canon):
                logger.info(
                    "Filtro año mínimo aplicado en %s: %d -> %d (min_year=%d)",
                    name,
                    before_rows,
                    len(df_canon),
                    SNIES_MIN_YEAR_TO_LOAD,
                )
            if df_canon.empty:
                upsert_csv_load_artifact(
                    conn,
                    dataset_type="estudiantes_matriculados",
                    csv_path=str(csv_path),
                    csv_hash=csv_hash,
                    target_table=TARGET_TABLE,
                    csv_loaded=1,
                )
                logger.info("Sin filas >= %d en %s; marcado como procesado.", SNIES_MIN_YEAR_TO_LOAD, name)
                loaded_files += 1
                continue
            if unmapped:
                logger.warning(
                    "Columnas sin homologar en %s (%d): %s",
                    name,
                    len(unmapped),
                    ", ".join(unmapped[:15]) + (" ..." if len(unmapped) > 15 else ""),
                )

            quality = _quality_null_rates(df_canon, CRITICAL_COLUMNS)
            problematic = [k for k, v in quality.items() if v > NULL_RATE_WARN_THRESHOLD]
            if problematic:
                logger.warning(
                    "Calidad %s: null_rate alto en %s | rates=%s",
                    name,
                    problematic,
                    {k: round(v, 4) for k, v in quality.items()},
                )

            if must_replace_first_write or not table_already_exists:
                # Crea tabla con reemplazo en la primera carga
                load_dataframe_to_postgres(df_canon, TARGET_TABLE, if_exists="replace")
                table_already_exists = True
                must_replace_first_write = False
            else:
                load_dataframe_to_postgres(df_canon, TARGET_TABLE, if_exists="append")

            upsert_csv_load_artifact(
                conn,
                dataset_type="estudiantes_matriculados",
                csv_path=str(csv_path),
                csv_hash=csv_hash,
                target_table=TARGET_TABLE,
                csv_loaded=1,
            )
            loaded_files += 1
            logger.info("Cargado OK: %s", name)

    logger.info("Carga matriculados unificada finalizada. archivos cargados=%d", loaded_files)
    return loaded_files

