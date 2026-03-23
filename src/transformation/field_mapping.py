"""
Genera mapeos de nombres de campos antiguos -> canónicos (2024) usando metadatos.

Estrategia:
- 2024 es el esquema canónico.
- Para años viejos (2020/2023), se busca el mejor match en 2024 por similitud de:
  - Descripción del campo (principal)
  - Dominio/lista de valores (apoyo)
  - Tipo de datos (apoyo)
  - Nombre del campo (fallback)
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, asdict
from difflib import SequenceMatcher
from pathlib import Path
from typing import Optional

import pandas as pd

from src.config import PROJECT_ROOT
from src.utils.logger import get_logger

logger = get_logger(__name__)


METADATA_DIR = PROJECT_ROOT / "staging_csv" / "metadatos_bases_consolidadas"
MAPPINGS_DIR = PROJECT_ROOT / "mappings"


def _strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def _norm_text(s: str) -> str:
    s = (s or "").strip()
    s = _strip_accents(s).lower()
    s = re.sub(r"\\s+", " ", s)
    return s


def _similarity(a: str, b: str) -> float:
    a2, b2 = _norm_text(a), _norm_text(b)
    if not a2 or not b2:
        return 0.0
    return SequenceMatcher(None, a2, b2).ratio()


@dataclass(frozen=True)
class MetaField:
    raw_name: str
    description: str
    domain: str
    data_type: str


def _read_metadata_table(path: Path) -> list[MetaField]:
    """
    Lee la tabla de diccionario de un metadato (matriculados, etc).
    El CSV incluye líneas de encabezado arriba; la tabla empieza en la fila:
      Nombre del Campo, Descripción del Campo, Dominio..., Tipo...
    """
    # Estos CSV pueden venir con encodings inconsistentes. Usamos decode con errors='replace'
    # y elegimos el que tenga menos caracteres de reemplazo.
    raw_bytes = path.read_bytes()
    text_utf8 = raw_bytes.decode("utf-8", errors="replace")
    text_latin1 = raw_bytes.decode("latin-1", errors="replace")
    chosen = text_utf8 if text_utf8.count("�") <= text_latin1.count("�") else text_latin1

    from io import StringIO

    # Detectar la línea real del archivo donde empieza la cabecera de la tabla
    header_line = None
    for i, line in enumerate(chosen.splitlines()):
        if line.strip().startswith("Nombre del Campo,"):
            header_line = i
            break
    if header_line is None:
        raise ValueError(f"No se encontró cabecera 'Nombre del Campo' en {path}")

    tbl = pd.read_csv(StringIO(chosen), skiprows=header_line, dtype=str)
    # quitar fila template (campo vacío)
    if len(tbl) and (pd.isna(tbl.iloc[0, 0]) or str(tbl.iloc[0, 0]).strip() == ""):
        tbl = tbl.iloc[1:].copy()
    tbl.columns = [str(c).strip() for c in tbl.columns]

    field_col = next((c for c in tbl.columns if _norm_text(c) == "nombre del campo"), tbl.columns[0])
    desc_col = next((c for c in tbl.columns if _norm_text(c).startswith("descripcion")), "")
    domain_col = next((c for c in tbl.columns if _norm_text(c).startswith("dominio")), "")
    type_col = next((c for c in tbl.columns if _norm_text(c).startswith("tipo")), "")

    out: list[MetaField] = []
    for _, r in tbl.iterrows():
        raw = str(r.get(field_col, "")).strip()
        if (not raw) or raw == "Nombre del Campo" or raw.lower().startswith("nombre del campo"):
            continue
        out.append(
            MetaField(
                raw_name=raw,
                description=str(r.get(desc_col, "")).strip() if desc_col else "",
                domain=str(r.get(domain_col, "")).strip() if domain_col else "",
                data_type=str(r.get(type_col, "")).strip() if type_col else "",
            )
        )
    return out


@dataclass
class MappingCandidate:
    old_raw_name: str
    new_raw_name: str
    score: float
    score_description: float
    score_domain: float
    score_type: float
    score_name: float
    needs_review: bool


def build_mapping(
    dataset_sheet: str,
    old_year: int,
    new_year: int = 2024,
    min_score_auto: float = 0.88,
    min_score_keep: float = 0.70,
) -> dict:
    """
    Construye mapeo old_year -> new_year para una hoja (ej: matriculados).
    Retorna un dict con:
      - mapping: {old_raw_name: new_raw_name}
      - candidates: lista con scores (para auditoría)
      - unmatched_old: campos viejos sin match razonable
    """
    old_path = METADATA_DIR / f"{old_year}_metadatos_bases_consolidadas__{dataset_sheet}.csv"
    new_path = METADATA_DIR / f"{new_year}_metadatos_bases_consolidadas__{dataset_sheet}.csv"

    old_fields = _read_metadata_table(old_path)
    new_fields = _read_metadata_table(new_path)

    mapping: dict[str, str] = {}
    candidates: list[MappingCandidate] = []
    unmatched_old: list[str] = []

    for f_old in old_fields:
        best: Optional[MappingCandidate] = None
        for f_new in new_fields:
            sd = _similarity(f_old.description, f_new.description)
            sdom = _similarity(f_old.domain, f_new.domain)
            st = _similarity(f_old.data_type, f_new.data_type)
            sn = _similarity(f_old.raw_name, f_new.raw_name)
            # peso: descripción manda
            score = 0.70 * sd + 0.15 * sdom + 0.05 * st + 0.10 * sn
            cand = MappingCandidate(
                old_raw_name=f_old.raw_name,
                new_raw_name=f_new.raw_name,
                score=score,
                score_description=sd,
                score_domain=sdom,
                score_type=st,
                score_name=sn,
                needs_review=score < min_score_auto,
            )
            if best is None or cand.score > best.score:
                best = cand

        if best is None or best.score < min_score_keep:
            unmatched_old.append(f_old.raw_name)
            continue

        mapping[f_old.raw_name] = best.new_raw_name
        candidates.append(best)

    candidates.sort(key=lambda c: c.score)
    return {
        "dataset_sheet": dataset_sheet,
        "old_year": old_year,
        "new_year": new_year,
        "min_score_auto": min_score_auto,
        "min_score_keep": min_score_keep,
        "mapping": mapping,
        "candidates": [asdict(c) for c in candidates],
        "unmatched_old": unmatched_old,
    }


def write_mapping_file(payload: dict, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    logger.info("Mapping escrito: %s", out_path)
    return out_path

