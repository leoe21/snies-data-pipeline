"""
Configuración central del pipeline SNIES.
Variables de entorno y constantes del proyecto.
Las credenciales de BD se leen desde .env (copiar desde .env.example).
"""

import os
from pathlib import Path

# Rutas base del proyecto (asumiendo ejecución desde raíz o con PYTHONPATH)
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# Cargar .env desde la raíz del proyecto (si existe)
try:
    from dotenv import load_dotenv
    load_dotenv(PROJECT_ROOT / ".env")
except ImportError:
    pass
DESCARGAS_ROOT = PROJECT_ROOT / "descargas"
STAGING_CSV_ROOT = PROJECT_ROOT / "staging_csv"
LOGS_ROOT = PROJECT_ROOT / "logs"

# Subcarpetas de descarga (deben coincidir con el mapeo de tipos)
SUBCARPETAS = [
    "estudiantes_admitidos",
    "estudiantes_inscritos",
    "docentes",
    "estudiantes_matriculados",
    "estudiantes_matriculados_en_primer_curso",
    "administrativos",
    "estudiantes_graduados",
    "metadatos_bases_consolidadas",
]

# URL del portal SNIES
SNIES_PORTAL_URL = "https://snies.mineducacion.gov.co/portal/ESTADISTICAS/Bases-consolidadas/"
# Base para construir URL de descarga
SNIES_BASE_DOMAIN = "https://snies.mineducacion.gov.co"
SNIES_BASE_DOWNLOAD_URL = "https://snies.mineducacion.gov.co/1778"

# Descargas
REQUEST_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}
DOWNLOAD_RETRIES = 3
RETRY_BACKOFF_SECONDS = 2
PAUSE_BETWEEN_REQUESTS_SECONDS = 1.0

# Base de datos PostgreSQL (usar variables de entorno en producción)
def _env(key: str, default: str = "") -> str:
    return os.environ.get(key, default).strip() or default

DB_HOST = _env("SNIES_DB_HOST", "localhost")
DB_PORT = _env("SNIES_DB_PORT", "5432")
DB_NAME = _env("SNIES_DB_NAME", "snies_pipeline")
DB_USER = _env("SNIES_DB_USER", "postgres")
DB_PASSWORD = _env("SNIES_DB_PASSWORD", "")
DB_SSLMODE = _env("SNIES_DB_SSLMODE", "prefer")

# Filtro global de años para carga analítica.
# Puedes subir/bajar este valor por entorno (ej. 2014 por defecto).
SNIES_MIN_YEAR_TO_LOAD = int(_env("SNIES_MIN_YEAR_TO_LOAD", "2014"))
# Guardrail de dominio histórico para graduados (dataset semilla inicia en 2001).
SNIES_GRADUADOS_ABSOLUTE_MIN_YEAR = int(_env("SNIES_GRADUADOS_ABSOLUTE_MIN_YEAR", "2001"))

def get_connection_string() -> str:
    return (
        f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}?sslmode={DB_SSLMODE}"
    )
