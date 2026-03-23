"""
Punto de entrada del pipeline de INGESTA.
Descarga de archivos Excel desde el portal SNIES con control vía PostgreSQL.
"""

import sys
from pathlib import Path

# Asegurar que el proyecto esté en el path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.ingestion import run_ingestion
from src.utils.logger import setup_logger, get_logger


def main() -> None:
    setup_logger("snies_ingestion", log_to_file=True)
    logger = get_logger("snies_ingestion")
    try:
        run_ingestion()
    except Exception as e:
        logger.exception("Error en pipeline de ingesta: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
