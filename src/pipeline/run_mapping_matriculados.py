"""
Runner: genera mapeo de campos históricos -> 2024 para MATRICULADOS usando metadatos.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.transformation.field_mapping import build_mapping, write_mapping_file
from src.utils.logger import setup_logger, get_logger


def main() -> None:
    setup_logger("snies_mappings", log_to_file=True)
    logger = get_logger("snies_mappings")

    # Generar mapeos 2020->2024 y 2023->2024 (cuando existen metadatos)
    for old_year in (2020, 2023):
        payload = build_mapping(dataset_sheet="matriculados", old_year=old_year, new_year=2024)
        out_path = PROJECT_ROOT / "mappings" / "matriculados" / f"{old_year}_to_2024.json"
        write_mapping_file(payload, out_path)
        logger.info(
            "matriculados %d->2024: mapping=%d unmatched_old=%d",
            old_year,
            len(payload["mapping"]),
            len(payload["unmatched_old"]),
        )


if __name__ == "__main__":
    main()

