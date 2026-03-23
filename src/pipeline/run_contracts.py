"""
Genera contratos (diccionarios canónicos) a partir de metadatos en staging_csv.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.transformation.metadata_contracts import generate_all_contracts
from src.utils.logger import setup_logger, get_logger


def main() -> None:
    setup_logger("snies_contracts", log_to_file=True)
    logger = get_logger("snies_contracts")
    try:
        out = generate_all_contracts(year=2024, include_variants_from_year=2020)
        logger.info("Contratos generados: %d", len(out))
    except Exception as e:
        logger.exception("Error generando contratos: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()

