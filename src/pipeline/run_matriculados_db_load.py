"""
Runner: Carga unificada de MATRICULADOS a PostgreSQL.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.transformation.load_matriculados_db import load_matriculados_unified_to_db
from src.utils.logger import setup_logger, get_logger


def main() -> None:
    setup_logger("snies_matriculados_load", log_to_file=True)
    logger = get_logger("snies_matriculados_load")
    try:
        n = load_matriculados_unified_to_db()
        logger.info("Carga matriculados finalizada. archivos cargados=%d", n)
    except Exception as e:
        logger.exception("Error en carga matriculados: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()

