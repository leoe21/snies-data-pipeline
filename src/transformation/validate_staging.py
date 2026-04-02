"""
Validación de CSVs en staging_csv/ contra contratos (contracts/).

Objetivo:
- Detectar diferencias de columnas (faltantes/extras) antes de transformar.
- Considerar que algunos CSVs tienen preámbulo (títulos) y la tabla empieza más abajo.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pandas as pd

from src.config import PROJECT_ROOT
from src.transformation.csv_reader import read_staging_csv
from src.utils.logger import get_logger

logger = get_logger(__name__)


CONTRACTS_ROOT = PROJECT_ROOT / "contracts"
STAGING_ROOT = PROJECT_ROOT / "staging_csv"

# folder -> contract sheet
DATASET_TO_CONTRACT = {
    "docentes": "docentes",
    "administrativos": "administrativos",
    "estudiantes_admitidos": "admitidos",
    "estudiantes_inscritos": "inscritos",
    "estudiantes_matriculados": "matriculados",
    "estudiantes_matriculados_en_primer_curso": "primer_curso",
    "estudiantes_graduados": "graduados",
}


@dataclass
class ValidationResult:
    dataset: str
    file: str
    contract: str
    missing_columns: list[str]
    extra_columns: list[str]


def _load_contract_fields(contract_sheet: str, contract_year: int) -> set[str]:
    p = CONTRACTS_ROOT / str(contract_year) / f"{contract_sheet}.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    # expected raw variants for header matching; for validation use canonical_name set
    return {f["canonical_name"] for f in data.get("fields", []) if f.get("canonical_name")}


def validate_one_csv(path: Path, *, contract_year: int = 2024) -> Optional[ValidationResult]:
    dataset = path.parent.name
    if dataset == "metadatos_bases_consolidadas":
        return None
    # Ignorar 2013: estructura histórica diferente (más ruido que señal)
    if path.name.startswith("2013_"):
        return None
    contract_sheet = DATASET_TO_CONTRACT.get(dataset)
    if not contract_sheet:
        logger.warning("Sin contrato asociado para dataset '%s' (%s)", dataset, path.name)
        return None

    expected = _load_contract_fields(contract_sheet, contract_year=contract_year)
    # leer como string para evitar warnings de mixed types
    df = read_staging_csv(path, dtype=str)
    actual = {str(c).strip() for c in df.columns if str(c).strip()}

    # canonicalizar columnas del CSV igual que contratos (reuse canonicalize_field_name)
    from src.transformation.metadata_contracts import canonicalize_field_name

    actual_canon = {canonicalize_field_name(c) for c in actual}
    missing = sorted(expected - actual_canon)
    extra = sorted(actual_canon - expected)
    return ValidationResult(
        dataset=dataset,
        file=str(path),
        contract=str(CONTRACTS_ROOT / str(contract_year) / f"{contract_sheet}.json"),
        missing_columns=missing,
        extra_columns=extra,
    )


def validate_all_staging(*, contract_year: int = 2024) -> list[ValidationResult]:
    results: list[ValidationResult] = []
    for dataset_dir in STAGING_ROOT.iterdir():
        if not dataset_dir.is_dir():
            continue
        if dataset_dir.name == "metadatos_bases_consolidadas":
            continue
        for csv in dataset_dir.glob("*.csv"):
            r = validate_one_csv(csv, contract_year=contract_year)
            if r:
                results.append(r)
    return results

