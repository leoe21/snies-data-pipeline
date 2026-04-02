"""
Runner: valida staging_csv/ contra contracts/2024.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.transformation.validate_staging import validate_all_staging
from src.utils.logger import setup_logger, get_logger


def main() -> None:
    setup_logger("snies_validation", log_to_file=True)
    logger = get_logger("snies_validation")

    contract_year = 2024
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        contract_year = int(sys.argv[1])

    results = validate_all_staging(contract_year=contract_year)
    logger.info("Validaciones ejecutadas: %d", len(results))
    logger.info("Año de contrato usado: %d", contract_year)

    # resumen por archivo con problemas
    problems = [r for r in results if r.missing_columns or r.extra_columns]
    logger.info("Archivos con diferencias vs contrato: %d", len(problems))
    for r in problems[:25]:
        logger.info(
            "dataset=%s file=%s missing=%d extra=%d",
            r.dataset,
            Path(r.file).name,
            len(r.missing_columns),
            len(r.extra_columns),
        )


if __name__ == "__main__":
    main()

