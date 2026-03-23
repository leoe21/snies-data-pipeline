"""
Punto de entrada: conversión RAW Excel -> STAGING CSV.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.transformation.excel_to_csv import run_csv_staging
from src.utils.logger import setup_logger, get_logger


def main() -> None:
    setup_logger("snies_csv_staging", log_to_file=True)
    logger = get_logger("snies_csv_staging")
    try:
        run_csv_staging(force=False)
    except Exception as e:
        logger.exception("Error en pipeline de CSV staging: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()

