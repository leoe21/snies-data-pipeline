"""
Punto de entrada del pipeline (de Excel -> PostgreSQL).

Ejecuta:
1) Ingesta: descarga Excels desde SNIES (controlada por PostgreSQL)
2) CSV staging: convierte los Excels descargados a CSVs en staging_csv/
3) Contratos: genera diccionarios canónicos desde metadatos (contracts/)
4) Mapeos MATRICULADOS: históricos -> canónico (para renombres)
5) Load analítico: carga unificada a PostgreSQL en snies_matriculados
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.ingestion import run_ingestion
from src.transformation.excel_to_csv import run_csv_staging
from src.transformation.metadata_contracts import generate_all_contracts
from src.transformation.field_mapping import build_mapping, write_mapping_file
from src.transformation.validate_staging import validate_all_staging
from src.transformation.load_matriculados_db import load_matriculados_unified_to_db
from src.transformation.load_primer_curso_db import load_primer_curso_unified_to_db
from src.transformation.load_inscritos_db import load_inscritos_unified_to_db
from src.transformation.load_admitidos_db import load_admitidos_unified_to_db
from src.transformation.load_docentes_db import load_docentes_unified_to_db
from src.transformation.load_administrativos_db import load_administrativos_unified_to_db
from src.transformation.load_graduados_db import load_graduados_unified_to_db
from src.utils.logger import setup_logger, get_logger
from src.config import (
    PROJECT_ROOT,
    SNIES_STAGING_VALIDATION_ABORT_ON_MISSING,
    SNIES_STAGING_VALIDATION_STRICT,
)


DATASET_SHEETS = (
    "matriculados",
    "primer_curso",
    "inscritos",
    "admitidos",
    "docentes",
    "administrativos",
    "graduados",
)

REQUIRED_OLD_YEARS = (2020, 2023)


def _infer_latest_metadata_year() -> int:
    """
    Busca el mayor <year> disponible en staging_csv/metadatos_bases_consolidadas.
    """
    base = PROJECT_ROOT / "staging_csv" / "metadatos_bases_consolidadas"
    if not base.exists():
        raise FileNotFoundError(f"No existe: {base}")

    years: list[int] = []
    for p in base.glob("*_metadatos_bases_consolidadas__*.csv"):
        # Ej: 2024_metadatos_bases_consolidadas__matriculados.csv
        parts = p.name.split("_", 1)
        if parts and parts[0].isdigit():
            years.append(int(parts[0]))
    if not years:
        raise FileNotFoundError(f"No se pudo inferir el año en: {base}")
    return max(years)


def _validate_required_metadata(canonical_year: int) -> None:
    """
    Falla temprano si faltan metadatos requeridos para construir mapeos
    usados por los loaders unificados.
    """
    base = PROJECT_ROOT / "staging_csv" / "metadatos_bases_consolidadas"
    missing: list[str] = []
    for dataset_sheet in DATASET_SHEETS:
        canonical_path = base / f"{canonical_year}_metadatos_bases_consolidadas__{dataset_sheet}.csv"
        if not canonical_path.exists():
            missing.append(str(canonical_path))
        for old_year in REQUIRED_OLD_YEARS:
            old_path = base / f"{old_year}_metadatos_bases_consolidadas__{dataset_sheet}.csv"
            if not old_path.exists():
                missing.append(str(old_path))

    if missing:
        missing_list = "\n - " + "\n - ".join(sorted(missing))
        raise FileNotFoundError(
            "Faltan metadatos requeridos para generar mapeos obligatorios. "
            f"Revise staging_csv/metadatos_bases_consolidadas:{missing_list}"
        )


def _validate_required_mappings(canonical_year: int) -> None:
    """
    Falla temprano si después de generar mapeos falta alguno obligatorio.
    """
    missing: list[str] = []
    for dataset_sheet in DATASET_SHEETS:
        for old_year in REQUIRED_OLD_YEARS:
            mapping_path = (
                PROJECT_ROOT
                / "mappings"
                / dataset_sheet
                / f"{old_year}_to_{canonical_year}.json"
            )
            if not mapping_path.exists():
                missing.append(str(mapping_path))

    if missing:
        missing_list = "\n - " + "\n - ".join(sorted(missing))
        raise FileNotFoundError(
            "Faltan mapeos obligatorios para la carga unificada. "
            f"Revise generación de mappings:{missing_list}"
        )


def main() -> None:
    setup_logger("snies_pipeline", log_to_file=True)
    logger = get_logger("snies_pipeline")

    try:
        logger.info("Inicio pipeline: ingesta (Excel).")
        run_ingestion()

        logger.info("Inicio pipeline: staging CSV (Excel -> CSV).")
        run_csv_staging(force=False)

        canonical_year = _infer_latest_metadata_year()
        logger.info("Contratos: metadato canónico (latest) = %d", canonical_year)
        _validate_required_metadata(canonical_year=canonical_year)

        logger.info("Inicio pipeline: contratos (metadatos -> contracts/).")
        out = generate_all_contracts(year=canonical_year, include_variants_from_year=2020)
        logger.info("Contratos generados: %d", len(out))

        # Mapeos para datasets unificados (renombres desde años históricos).
        for dataset_sheet in DATASET_SHEETS:
            for old_year in REQUIRED_OLD_YEARS:
                payload = build_mapping(
                    dataset_sheet=dataset_sheet,
                    old_year=old_year,
                    new_year=canonical_year,
                )
                out_path = (
                    PROJECT_ROOT
                    / "mappings"
                    / dataset_sheet
                    / f"{old_year}_to_{canonical_year}.json"
                )
                write_mapping_file(payload, out_path)
        _validate_required_mappings(canonical_year=canonical_year)

        logger.info("Inicio pipeline: validación de staging contra contratos.")
        validation_results = validate_all_staging(contract_year=canonical_year)
        missing_problems = [r for r in validation_results if r.missing_columns]
        extra_problems = [r for r in validation_results if r.extra_columns]
        logger.info(
            "Validación staging: archivos=%d con_missing=%d con_extra=%d",
            len(validation_results),
            len(missing_problems),
            len(extra_problems),
        )
        if extra_problems:
            log_fn = logger.error if SNIES_STAGING_VALIDATION_STRICT else logger.warning
            log_fn(
                "Se detectaron columnas extra en %d archivos (se registran para seguimiento).",
                len(extra_problems),
            )
        if missing_problems:
            # Los años viejos suelen no traer todas las columnas del contrato canónico;
            # los loaders unificados rellenan con NA. Solo abortar si se pide explícitamente.
            sample = "\n - " + "\n - ".join(
                f"{Path(r.file).name}: {len(r.missing_columns)} faltantes"
                for r in missing_problems[:10]
            )
            log_fn = logger.error if SNIES_STAGING_VALIDATION_STRICT else logger.warning
            log_fn(
                "Validación staging: columnas faltantes vs contrato (esperable en históricos; muestra):%s",
                sample,
            )
            if SNIES_STAGING_VALIDATION_ABORT_ON_MISSING:
                raise ValueError(
                    "Validación staging abortada: SNIES_STAGING_VALIDATION_ABORT_ON_MISSING=true. "
                    f"Archivos afectados (muestra):{sample}"
                )

        logger.info("Inicio pipeline: load analítico (staging -> snies_matriculados).")
        load_matriculados_unified_to_db()
        logger.info("Inicio pipeline: load analítico (staging -> snies_primer_curso).")
        load_primer_curso_unified_to_db()
        logger.info("Inicio pipeline: load analítico (staging -> snies_inscritos).")
        load_inscritos_unified_to_db()
        logger.info("Inicio pipeline: load analítico (staging -> snies_admitidos).")
        load_admitidos_unified_to_db()
        logger.info("Inicio pipeline: load analítico (staging -> snies_docentes).")
        load_docentes_unified_to_db()
        logger.info("Inicio pipeline: load analítico (staging -> snies_administrativos).")
        load_administrativos_unified_to_db()
        logger.info("Inicio pipeline: load analítico (staging -> snies_graduados).")
        load_graduados_unified_to_db()

        logger.info("Pipeline finalizado (Excel -> snies_matriculados + snies_primer_curso + snies_inscritos + snies_admitidos + snies_docentes + snies_administrativos + snies_graduados).")
    except Exception as e:
        logger.exception("Error en pipeline principal: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()

