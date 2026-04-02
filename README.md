# SNIES Data Pipeline

Pipeline de ingeniería de datos para descargar, organizar, transformar y almacenar datasets del **Sistema Nacional de Información de la Educación Superior (SNIES)** de Colombia.

## Estructura del proyecto

```
snies-data-pipeline/
├── alembic/              # Migraciones de esquema (Alembic)
│   ├── versions/         # Scripts de migración (ej: get_resource_id)
│   └── env.py            # Usa src.config para la URL de BD
├── src/
│   ├── config/           # Configuración (settings, rutas, BD)
│   ├── database/         # Conexión, modelos (SQLAlchemy), consultas (get_resource_id)
│   ├── ingestion/        # Extracción de enlaces, descarga, control de recursos
│   ├── transformation/   # Lectura Excel, limpieza, estandarización, carga a BD
│   ├── utils/            # Logger, file_manager, string_utils (mapeo título→carpeta)
│   └── pipeline/         # Puntos de entrada: run_ingestion, run_transformation
├── descargas/            # Archivos Excel por tipo (docentes, estudiantes_*, etc.)
├── staging_csv/          # CSVs generados desde Excel (staging)
├── logs/                 # Logs de ingesta y transformación
├── alembic.ini           # Configuración de Alembic
├── .env.example         # Plantilla de variables (copiar a .env con credenciales)
├── scripts/              # Utilidades de despliegue (p. ej. snies_operate.sh)
├── .gitignore
├── requirements.txt
└── README.md
```

## Requisitos

- Python 3.10+
- PostgreSQL (para control de descargas y tablas analíticas)
- Variables de entorno para la base de datos (opcional; por defecto `localhost`, usuario `postgres`)

## Instalación

```bash
cd snies-data-pipeline
python -m venv .venv
.venv\Scripts\activate   # Windows
# source .venv/bin/activate   # Linux/Mac
pip install -r requirements.txt
```

## Configuración de PostgreSQL

Las credenciales se leen desde un archivo **`.env`** en la raíz del proyecto (cargado con `python-dotenv`). Usa el ejemplo como plantilla:

```bash
cp .env.example .env
# Editar .env y completar SNIES_DB_PASSWORD y el resto si aplica.
```

Variables que reconoce el proyecto:

- `SNIES_DB_HOST` (default: localhost)
- `SNIES_DB_PORT` (default: 5432)
- `SNIES_DB_NAME` (default: snies_pipeline)
- `SNIES_DB_USER` (default: postgres)
- `SNIES_DB_PASSWORD`
- `SNIES_DB_SSLMODE` (default: prefer)

**Importante:** `.env` está en `.gitignore`; no se sube al repositorio. Solo se versiona `.env.example`.

### Migraciones con Alembic

El esquema de control (tabla `get_resource_id`) está versionado con **Alembic**. Antes de la primera ejecución del pipeline, aplicar las migraciones desde la **raíz del proyecto**:

```bash
alembic upgrade head
```

Comandos útiles:

- `alembic current` — revisión actual
- `alembic history` — listado de migraciones
- `alembic revision -m "descripción"` — crear nueva migración
- `alembic revision --autogenerate -m "descripción"` — generar migración a partir de `src.database.models`

Si no ejecutas Alembic, la ingesta sigue creando la tabla con `CREATE TABLE IF NOT EXISTS` como respaldo.

### Script de operación (Linux / Git Bash)

`alembic upgrade head` solo aplica migraciones **pendientes**; no hace falta detectar manualmente el estado. El script `scripts/snies_operate.sh` encadena instalación de dependencias, migraciones y pipeline (opcional).

Desde la raíz del proyecto, con `.env` ya configurado (Python lo lee vía `dotenv`; no hace falta `export` manual):

```bash
chmod +x scripts/snies_operate.sh
./scripts/snies_operate.sh
```

Variantes:

```bash
./scripts/snies_operate.sh --migrate-only   # pip (si no usas --no-install) + alembic upgrade head
./scripts/snies_operate.sh --no-install     # omitir pip install
./scripts/snies_operate.sh --no-pipeline    # migraciones sin ejecutar run_pipeline
./scripts/snies_operate.sh --tests          # tras migraciones, pytest -q
./scripts/snies_operate.sh --help
```

Si existe `.venv`, el script la activa automáticamente. Variable opcional: `SNIES_PYTHON` para forzar el intérprete.

## Ejecución

### Ejecutar todo (hasta CSV)

Si quieres correr **todo el proceso actual** (descargar Excels y convertir a CSV) con un solo comando:

```bash
python src/pipeline/run_pipeline.py
```

### Ejecución programada (Scheduler semestral)

Para operación en servidor, el proyecto incluye un scheduler portable con APScheduler:

```bash
python src/pipeline/run_scheduler.py
```

Modo ejecución única (útil para pruebas operativas o triggers manuales):

```bash
python src/pipeline/run_scheduler.py --run-once
```

Variables de entorno de scheduler (ver `.env.example`):

- `SNIES_SCHEDULER_ENABLED` (default: true)
- `SNIES_SCHEDULER_TIMEZONE` (default: UTC)
- `SNIES_SCHEDULER_MONTHS` (default: `1,7`)
- `SNIES_SCHEDULER_DAY` (default: 1)
- `SNIES_SCHEDULER_HOUR` (default: 2)
- `SNIES_SCHEDULER_MINUTE` (default: 0)
- `SNIES_SCHEDULER_MISFIRE_GRACE_SECONDS` (default: 86400)
- `SNIES_SCHEDULER_COALESCE` (default: true)
- `SNIES_SCHEDULER_MAX_INSTANCES` (default: 1)
- `SNIES_STAGING_VALIDATION_STRICT` (default: false, si true registra hallazgos como ERROR en log)
- `SNIES_STAGING_VALIDATION_ABORT_ON_MISSING` (default: false, si true detiene el pipeline ante columnas faltantes vs contrato; los históricos suelen dispararlo)

Ejemplo de cron equivalente por defecto: 1 de enero y 1 de julio a las 02:00 (UTC).

### 1. Ingesta (descarga de Excel)

Desde la **raíz del proyecto** (para que `src` sea importable):

```bash
python src/pipeline/run_ingestion.py
```

- Extrae enlaces del portal SNIES (href, title).
- Inserta recursos nuevos en `get_resource_id` con `download = 0`.
- Descarga solo los que tienen `download = 0`, guarda en `descargas/<tipo>/<año>_<tipo>.xlsx`.
- Actualiza `download = 1` tras cada descarga exitosa.
- Incluye reintentos, pausas entre requests y logging.

### 2. Transformación (limpieza y carga analítica)

### 2.1 Staging CSV (Excel -> CSV)

Este paso convierte automáticamente los Excels descargados en `descargas/` a CSVs en `staging_csv/`.
Está diseñado para ser **idempotente** y detectar cambios: guarda el estado (hash + flags) en PostgreSQL en la tabla `resource_artifacts`.

```bash
python src/pipeline/run_csv_staging.py
```

```bash
python src/pipeline/run_transformation.py
```

- Lee todos los `.csv` en `staging_csv/` (si existen). Si no hay CSVs, cae a leer Excels en `descargas/`.
- Limpia columnas, estandariza nombres y tipos.
- Carga cada dataset en una tabla PostgreSQL `snies_<tipo>` (ej: `snies_docentes`).
- En `run_pipeline.py` se ejecuta validación de staging contra contrato canónico antes de la carga.

### Validación staging manual

Puedes correr validación aislada (contra un año de contrato específico):

```bash
python src/pipeline/run_validate_staging.py 2024
```

Si no envías año, usa `2024` por defecto.

## Calidad de código

Comandos recomendados:

```bash
ruff check .
ruff format .
pytest -q
```

## Mapeo de carpetas (título → carpeta)

| Título (ejemplo)                    | Carpeta                              |
|-------------------------------------|--------------------------------------|
| Ir a Docentes 2024                  | docentes                             |
| Ir a Estudiantes Matriculados 2024  | estudiantes_matriculados             |
| Ir a Administrativos 2024           | administrativos                      |
| Ir a Estudiantes Admitidos 2024     | estudiantes_admitidos                |
| Ir a Estudiantes Inscritos 2024     | estudiantes_inscritos                 |
| Ir a Estudiantes Graduados 2024     | estudiantes_graduados                |
| Ir a Estudiantes Matriculados en Primer Curso 2024 | estudiantes_matriculados_en_primer_curso |
| Metadatos / Bases consolidadas      | metadatos_bases_consolidadas          |

## Buenas prácticas implementadas

- **Logging** en lugar de `print`; logs en `logs/`.
- **Manejo de errores** y reintentos en descargas.
- **Pausas** entre requests para no saturar el portal.
- **Control de duplicados** vía BD (`get_resource_id`) y por archivo local.
- **Funciones reutilizables** y separación de responsabilidades por módulo.
- **Detección automática** de recursos nuevos en cada ejecución de ingesta.

## Frecuencia recomendada

La **ingesta** está pensada para ejecutarse **cada 6 meses**; el sistema evita duplicados y solo descarga recursos nuevos o no descargados (`download = 0`). La **transformación** puede ejecutarse cada vez que se añadan nuevos archivos o se quiera refrescar las tablas analíticas.

## Despliegue sugerido en Linux (systemd)

Ejemplo de servicio para mantener el scheduler activo:

```ini
[Unit]
Description=SNIES Scheduler Service
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/snies-data-pipeline
ExecStart=/opt/snies-data-pipeline/.venv/bin/python src/pipeline/run_scheduler.py
Restart=always
RestartSec=10
User=snies
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
```

Luego:

```bash
sudo systemctl daemon-reload
sudo systemctl enable snies-scheduler
sudo systemctl start snies-scheduler
sudo systemctl status snies-scheduler
```
