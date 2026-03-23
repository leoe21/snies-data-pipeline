"""
Punto de entrada del pipeline de TRANSFORMACIÓN.
Lee STAGING CSV (preferido) o Excels descargados, limpia, estandariza y carga a PostgreSQL.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.utils import list_downloaded_excel_files, list_staging_csv_files
from src.utils.logger import setup_logger, get_logger
from src.transformation.excel_reader import read_excel_sheet
from src.transformation.csv_reader import read_staging_csv
from src.transformation.data_cleaning import clean_dataframe
from src.transformation.data_standardization import standardize_dataframe, dataset_type_from_path
from src.transformation.loader import load_dataframe_to_postgres, table_name_from_dataset_type


def process_one_excel(file_path: Path) -> bool:
    """
    Procesa un archivo Excel: leer primera hoja, limpiar, estandarizar, cargar.
    """
    logger = get_logger("snies_transformation")
    try:
        df = read_excel_sheet(file_path)
        if df.empty:
            logger.warning("Archivo vacío: %s", file_path)
            return False
        df = clean_dataframe(df)
        df = standardize_dataframe(df)
        dataset_type = dataset_type_from_path(file_path)
        table_name = table_name_from_dataset_type(dataset_type)
        load_dataframe_to_postgres(df, table_name, if_exists="replace")
        return True
    except Exception as e:
        logger.exception("Error procesando %s: %s", file_path, e)
        return False


def process_one_csv(file_path: Path) -> bool:
    """
    Procesa un CSV staging: limpiar, estandarizar, cargar.
    dataset_type se infiere por carpeta (staging_csv/<dataset>/...).
    """
    logger = get_logger("snies_transformation")
    try:
        df = read_staging_csv(file_path)
        if df.empty:
            logger.warning("CSV vacío: %s", file_path)
            return False
        df = clean_dataframe(df)
        df = standardize_dataframe(df)
        dataset_type = file_path.parent.name
        table_name = table_name_from_dataset_type(dataset_type)
        load_dataframe_to_postgres(df, table_name, if_exists="replace")
        return True
    except Exception as e:
        logger.exception("Error procesando %s: %s", file_path, e)
        return False


def main() -> None:
    setup_logger("snies_transformation", log_to_file=True)
    logger = get_logger("snies_transformation")

    csv_files = list_staging_csv_files()
    if csv_files:
        logger.info("Se encontraron CSVs en staging_csv/. Se transformarán estos archivos.")
        files = csv_files
        mode = "csv"
    else:
        files = list_downloaded_excel_files()
        mode = "excel"
        if not files:
            logger.warning(
                "No se encontraron archivos en staging_csv/ ni Excels en descargas/. Ejecute primero run_ingestion.py"
            )
            return

    logger.info("Archivos a transformar: %d", len(files))
    ok = 0
    for path in files:
        if (process_one_csv(path) if mode == "csv" else process_one_excel(path)):
            ok += 1
    logger.info("Transformación finalizada: %d/%d archivos procesados correctamente.", ok, len(files))


if __name__ == "__main__":
    main()
