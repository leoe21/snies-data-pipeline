#!/usr/bin/env bash
# SNIES Data Pipeline — preparación y ejecución en servidor (Linux / Git Bash).
#
# Uso:
#   ./scripts/snies_operate.sh                  # crea venv (si falta), instala deps, migraciones, pipeline
#   ./scripts/snies_operate.sh --migrate-only   # solo migraciones (+ pip)
#   ./scripts/snies_operate.sh --no-install     # no instala dependencias (asume venv ya con deps)
#   ./scripts/snies_operate.sh --tests          # tras migraciones, corre pytest (no pipeline)
#
# Variables opcionales:
#   SNIES_PYTHON   intérprete base para crear el venv (default: python/python3)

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

  ./scripts/snies_operate.sh              crea venv si falta + pip install + alembic upgrade head + run_pipeline
  ./scripts/snies_operate.sh --migrate-only   solo migraciones (+ pip si aplica)
  ./scripts/snies_operate.sh --no-install     omitir pip install (asume deps ya instaladas en .venv)
  ./scripts/snies_operate.sh --no-pipeline    migraciones sin pipeline
  ./scripts/snies_operate.sh --tests          pytest después de migraciones

Variables: SNIES_PYTHON (intérprete para crear el venv). Coloca .env en la raíz (lo lee Python/dotenv).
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

VENV_DIR="${PROJECT_ROOT}/.venv"

if [[ ! -d "${VENV_DIR}" ]]; then
  if [[ "${DO_INSTALL}" -eq 0 ]]; then
    echo "[snies_operate] ERROR: .venv no existe y se pidió --no-install."
    echo "[snies_operate] Crea el entorno antes o ejecuta sin --no-install."
    exit 2
  fi

  echo "[snies_operate] Creando virtual environment (.venv)..."
  if [[ -n "${SNIES_PYTHON:-}" ]]; then
    "${SNIES_PYTHON}" -m venv "${VENV_DIR}"
  elif command -v python >/dev/null 2>&1; then
    python -m venv "${VENV_DIR}"
  else
    python3 -m venv "${VENV_DIR}"
  fi
fi

# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"

# Una vez activado, `python`/`pip` apuntan al venv.
PYTHON_CMD="python"
PIP_CMD="python -m pip"

if [[ "${DO_INSTALL}" -eq 1 ]]; then
  echo "[snies_operate] Instalando dependencias (pip)..."
  ${PIP_CMD} install --disable-pip-version-check -r requirements.txt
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
#!/usr/bin/env bash
# SNIES Data Pipeline — preparación y ejecución en servidor (Linux / Git Bash).
#
# Uso:
#   ./scripts/snies_operate.sh                  # crea venv (si falta), instala deps, migraciones, pipeline
#   ./scripts/snies_operate.sh --migrate-only   # solo migraciones (+ pip)
#   ./scripts/snies_operate.sh --no-install     # no instala dependencias (asume venv ya con deps)
#   ./scripts/snies_operate.sh --tests          # tras migraciones, corre pytest (no pipeline)
#
# Variables opcionales:
#   SNIES_PYTHON   intérprete base para crear el venv (default: python/python3)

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

  ./scripts/snies_operate.sh              crea venv si falta + pip install + alembic upgrade head + run_pipeline
  ./scripts/snies_operate.sh --migrate-only   solo migraciones (+ pip si aplica)
  ./scripts/snies_operate.sh --no-install     omitir pip install (asume deps ya instaladas en .venv)
  ./scripts/snies_operate.sh --no-pipeline     migraciones sin pipeline
  ./scripts/snies_operate.sh --tests           pytest después de migraciones

Variables: SNIES_PYTHON (intérprete para crear el venv). Coloca .env en la raíz (lo lee Python/dotenv).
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

VENV_DIR="${PROJECT_ROOT}/.venv"

if [[ ! -d "${VENV_DIR}" ]]; then
  if [[ "${DO_INSTALL}" -eq 0 ]]; then
    echo "[snies_operate] ERROR: .venv no existe y se pidió --no-install."
    echo "[snies_operate] Crea el entorno antes o ejecuta sin --no-install."
    exit 2
  fi

  echo "[snies_operate] Creando virtual environment (.venv)..."
  if [[ -n "${SNIES_PYTHON:-}" ]]; then
    "${SNIES_PYTHON}" -m venv "${VENV_DIR}"
  elif command -v python >/dev/null 2>&1; then
    python -m venv "${VENV_DIR}"
  else
    python3 -m venv "${VENV_DIR}"
  fi
fi

# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"

# Una vez activado, `python`/`pip` apuntan al venv.
PYTHON_CMD="python"
PIP_CMD="python -m pip"

if [[ "${DO_INSTALL}" -eq 1 ]]; then
  echo "[snies_operate] Instalando dependencias (pip)..."
  ${PIP_CMD} install --disable-pip-version-check -r requirements.txt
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

VENV_DIR="${PROJECT_ROOT}/.venv"

if [[ ! -d "${VENV_DIR}" ]]; then
  if [[ "${DO_INSTALL}" -eq 0 ]]; then
    echo "[snies_operate] ERROR: .venv no existe y se pidió --no-install. "
    echo "[snies_operate] Crea el entorno antes o ejecuta sin --no-install."
    exit 2
  fi

  echo "[snies_operate] Creando virtual environment (.venv)..."
  if [[ -n "${SNIES_PYTHON:-}" ]]; then
    "${SNIES_PYTHON}" -m venv "${VENV_DIR}"
  elif command -v python >/dev/null 2>&1; then
    python -m venv "${VENV_DIR}"
  else
    python3 -m venv "${VENV_DIR}"
  fi
fi

# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"

# Una vez activado, `python` apunta al intérprete del venv.
PYTHON_CMD="python"
PIP_CMD="python -m pip"

if [[ "${DO_INSTALL}" -eq 1 ]]; then
  echo "[snies_operate] Instalando dependencias (pip)..."
  ${PIP_CMD} install --disable-pip-version-check -r requirements.txt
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
