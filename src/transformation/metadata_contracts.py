"""
Generación de contratos (diccionario canónico) a partir de metadatos en staging_csv.

Entrada esperada:
  staging_csv/metadatos_bases_consolidadas/{year}_metadatos_bases_consolidadas__{sheet}.csv

Salida:
  contracts/{year}/{sheet}.json

Nota:
  - Estos contratos NO transforman los datasets; solo formalizan nombres/tipos/dominios.
  - Sirven para que cambios entre años (2020 vs 2024) se gestionen por mapeo y no por inferencia.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

import pandas as pd

from src.config import PROJECT_ROOT
from src.utils.logger import get_logger

logger = get_logger(__name__)


CONTRACTS_ROOT = PROJECT_ROOT / "contracts"
METADATA_STAGING_DIR = PROJECT_ROOT / "staging_csv" / "metadatos_bases_consolidadas"


@dataclass(frozen=True)
class FieldSpec:
    raw_name: str
    canonical_name: str
    data_type: str
    description: str
    domain: str
    raw_variants: list[str]


def _strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def canonicalize_field_name(raw: str) -> str:
    """
    Convierte un nombre de campo (metadatos) a snake_case canónico.
    """
    s = (raw or "").strip()
    s = _strip_accents(s)
    s = s.lower()
    # reemplazar separadores por espacio
    s = s.replace("/", " ").replace("-", " ").replace("(", " ").replace(")", " ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = s.replace(" ", "_")
    return s


def _read_csv_flexible(path: Path) -> tuple[pd.DataFrame, str]:
    """
    Lee CSV de metadatos. Intenta UTF-8 y hace fallback a latin-1 (Excel/Windows).
    """
    encodings = ("utf-8-sig", "utf-8", "latin-1", "cp1252")
    last_error: Optional[Exception] = None
    for enc in encodings:
        try:
            return pd.read_csv(path, dtype=str, encoding=enc), enc
        except UnicodeDecodeError as exc:
            last_error = exc

    if last_error is not None:
        raise ValueError(f"No se pudo leer CSV con encodings conocidos: {path}") from last_error
    raise ValueError(f"No se pudo leer CSV: {path}")


def parse_metadata_dictionary(path: Path) -> tuple[dict, list[FieldSpec]]:
    """
    Parsea un CSV de metadatos (una hoja) y devuelve:
    - header_info: {nombre_base, definicion, elaborado_por, fecha}
    - fields: lista de FieldSpec
    """
    df, encoding_used = _read_csv_flexible(path)

    # Encuentra la fila donde empieza la tabla (primera col == 'Nombre del Campo')
    col0 = df.columns[0]
    start_idx = None
    for i, v in enumerate(df[col0].astype(str).tolist()):
        if v.strip() == "Nombre del Campo":
            start_idx = i
            break
    if start_idx is None:
        raise ValueError(f"No se encontró cabecera 'Nombre del Campo' en {path}")

    header_rows = df.iloc[:start_idx].copy()
    table, _ = _read_csv_flexible(path)
    table = table.iloc[start_idx:].copy()
    # re-leer con skiprows usando pandas para fijar headers reales
    table = pd.read_csv(path, skiprows=start_idx, dtype=str, encoding=encoding_used)

    # Si la primera fila es template (campo vacío), removerla
    if len(table) and (pd.isna(table.iloc[0, 0]) or str(table.iloc[0, 0]).strip() == ""):
        table = table.iloc[1:].copy()

    table.columns = [str(c).strip() for c in table.columns]
    # localizar nombres estándar de columnas (por si cambian)
    field_col = next((c for c in table.columns if c.strip().lower() == "nombre del campo"), table.columns[0])
    desc_col = next((c for c in table.columns if c.strip().lower().startswith("descrip")), "")
    domain_col = next((c for c in table.columns if c.strip().lower().startswith("dominio")), "")
    type_col = next((c for c in table.columns if c.strip().lower().startswith("tipo")), "")

    # Header info desde las filas iniciales
    header_info = {}
    for _, row in header_rows.iterrows():
        k = str(row.iloc[0]).strip().rstrip(":")
        v = str(row.iloc[1]).strip() if len(row) > 1 else ""
        if k:
            header_info[canonicalize_field_name(k)] = v

    # Construir FieldSpec (agrupando variantes por canonical_name)
    table[field_col] = table[field_col].astype(str).str.strip()
    table = table[table[field_col].ne("")]

    grouped: dict[str, dict] = {}
    for _, r in table.iterrows():
        raw_name = str(r.get(field_col, "")).strip()
        if not raw_name:
            continue
        canonical = canonicalize_field_name(raw_name)
        # Filtrar artefactos de parseo/cabecera que no son campos reales del dataset.
        if canonical in {"nan", "nombre_del_campo"}:
            continue
        if canonical not in grouped:
            grouped[canonical] = {
                "raw_name": raw_name,
                "canonical_name": canonical,
                "data_type": str(r.get(type_col, "")).strip() if type_col else "",
                "description": str(r.get(desc_col, "")).strip() if desc_col else "",
                "domain": str(r.get(domain_col, "")).strip() if domain_col else "",
                "raw_variants": [raw_name],
            }
        else:
            grouped[canonical]["raw_variants"].append(raw_name)

    # Preservar orden de aparición del metadato (no alfabético),
    # para que la tabla final respete el orden de columnas del diccionario.
    fields = [FieldSpec(**v) for v in grouped.values()]
    return header_info, fields


def generate_contract(year: int, sheet: str, include_variants_from_year: Optional[int] = None) -> Path:
    """
    Genera un contrato JSON para una hoja/dataset.
    Si include_variants_from_year se define, agrega raw_variants de ese año (si existen) al canonical match.
    """
    path_main = METADATA_STAGING_DIR / f"{year}_metadatos_bases_consolidadas__{sheet}.csv"
    header, fields = parse_metadata_dictionary(path_main)

    if include_variants_from_year is not None:
        path_old = METADATA_STAGING_DIR / f"{include_variants_from_year}_metadatos_bases_consolidadas__{sheet}.csv"
        if path_old.exists():
            _, old_fields = parse_metadata_dictionary(path_old)
            old_by_canon = {f.canonical_name: f for f in old_fields}
            merged = []
            for f in fields:
                old = old_by_canon.get(f.canonical_name)
                if old:
                    merged_variants = sorted(set(f.raw_variants + old.raw_variants))
                    merged.append(
                        FieldSpec(
                            raw_name=f.raw_name,
                            canonical_name=f.canonical_name,
                            data_type=f.data_type,
                            description=f.description,
                            domain=f.domain,
                            raw_variants=merged_variants,
                        )
                    )
                else:
                    merged.append(f)
            fields = merged

    out_dir = CONTRACTS_ROOT / str(year)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{sheet}.json"

    payload = {
        "year": year,
        "sheet": sheet,
        "source_csv": str(path_main),
        "header": header,
        "fields": [asdict(f) for f in fields],
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path


def generate_all_contracts(year: int = 2024, include_variants_from_year: Optional[int] = 2020) -> list[Path]:
    """
    Genera contratos para todas las hojas de metadatos disponibles para el año dado.
    """
    METADATA_STAGING_DIR.mkdir(parents=True, exist_ok=True)
    pattern = f"{year}_metadatos_bases_consolidadas__*.csv"
    paths = sorted(METADATA_STAGING_DIR.glob(pattern))
    if not paths:
        raise FileNotFoundError(f"No hay CSVs de metadatos para {year} en {METADATA_STAGING_DIR}")

    out_paths: list[Path] = []
    for p in paths:
        sheet = p.stem.split("__", 1)[-1]
        # Estas hojas son catálogos (no siguen el formato 'Nombre del Campo')
        if sheet in {"areas_y_nbc", "cine_2013_f_ac"}:
            logger.info("Omitiendo catálogo (no diccionario de campos): %s", p.name)
            continue
        out = generate_contract(year=year, sheet=sheet, include_variants_from_year=include_variants_from_year)
        out_paths.append(out)
        logger.info("Contrato generado: %s", out)
    return out_paths

