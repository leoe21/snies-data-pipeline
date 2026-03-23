"""
Runner: Carga unificada de INSCRITOS a PostgreSQL.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.transformation.load_inscritos_db import load_inscritos_unified_to_db
from src.utils.logger import setup_logger, get_logger


def main() -> None:
    setup_logger("snies_inscritos_load", log_to_file=True)
    logger = get_logger("snies_inscritos_load")
    try:
        n = load_inscritos_unified_to_db()
        logger.info("Carga inscritos finalizada. archivos cargados=%d", n)
    except Exception as e:
        logger.exception("Error en carga inscritos: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()

