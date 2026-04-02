#!/usr/bin/env bash
# SNIES Data Pipeline — preparación y ejecución en servidor (Linux / Git Bash).
#
# Uso:
#   ./scripts/snies_operate.sh                  # instala deps, migraciones, pipeline
#   ./scripts/snies_operate.sh --migrate-only   # solo migraciones (y deps si no se omite)
#   ./scripts/snies_operate.sh --no-install     # no ejecuta pip install
#   ./scripts/snies_operate.sh --tests          # tras migraciones, corre pytest (no pipeline)
#
# Variables opcionales:
#   SNIES_PYTHON   intérprete (default: python3 o python)
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_ROOT}"

DO_INSTALL=1
DO_MIGRATE=1
DO_PIPELINE=1
DO_TESTS=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --migrate-only)
      DO_PIPELINE=0
      ;;
    --no-install)
      DO_INSTALL=0
      ;;
    --no-pipeline)
      DO_PIPELINE=0
      ;;
    --tests)
      DO_TESTS=1
      DO_PIPELINE=0
      ;;
    -h|--help)
      cat <<'EOF'
SNIES operate — migraciones y pipeline

  ./scripts/snies_operate.sh              pip install, alembic upgrade head, run_pipeline
  ./scripts/snies_operate.sh --migrate-only   solo migraciones (+ pip si aplica)
  ./scripts/snies_operate.sh --no-install     omitir pip install
  ./scripts/snies_operate.sh --no-pipeline     migraciones (y pip) sin pipeline
  ./scripts/snies_operate.sh --tests           pytest después de migraciones

Variables: SNIES_PYTHON (intérprete), coloca .env en la raíz (lo lee Python/dotenv).
EOF
      exit 0
      ;;
    *)
      echo "Opción desconocida: $1" >&2
      exit 1
      ;;
  esac
  shift
done

if [[ -d "${PROJECT_ROOT}/.venv" ]]; then
  # shellcheck disable=SC1091
  source "${PROJECT_ROOT}/.venv/bin/activate"
fi

# Tras activate, suele existir `python` en el venv. Sin venv, se prueba python3.
if [[ -n "${SNIES_PYTHON:-}" ]]; then
  PYTHON_CMD="${SNIES_PYTHON}"
elif command -v python >/dev/null 2>&1; then
  PYTHON_CMD="python"
else
  PYTHON_CMD="python3"
fi

if [[ "${DO_INSTALL}" -eq 1 ]]; then
  echo "[snies_operate] Instalando dependencias (pip)..."
  "${PYTHON_CMD}" -m pip install -r requirements.txt
fi

if [[ "${DO_MIGRATE}" -eq 1 ]]; then
  echo "[snies_operate] Estado actual de migraciones:"
  "${PYTHON_CMD}" -m alembic current || true
  echo "[snies_operate] Aplicando migraciones pendientes (upgrade head)..."
  "${PYTHON_CMD}" -m alembic upgrade head
  echo "[snies_operate] Revisión aplicada:"
  "${PYTHON_CMD}" -m alembic current
fi

if [[ "${DO_TESTS}" -eq 1 ]]; then
  echo "[snies_operate] Ejecutando pruebas..."
  "${PYTHON_CMD}" -m pytest -q
fi

if [[ "${DO_PIPELINE}" -eq 1 ]]; then
  echo "[snies_operate] Ejecutando pipeline completo..."
  "${PYTHON_CMD}" src/pipeline/run_pipeline.py
fi

echo "[snies_operate] Listo."
