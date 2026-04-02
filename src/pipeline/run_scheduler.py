"""
Servicio de scheduler para ejecutar el pipeline SNIES de forma periódica.

Uso:
  python src/pipeline/run_scheduler.py --run-once
  python src/pipeline/run_scheduler.py
"""

import argparse
import signal
import sys
import time
from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import (
    SNIES_SCHEDULER_COALESCE,
    SNIES_SCHEDULER_DAY,
    SNIES_SCHEDULER_ENABLED,
    SNIES_SCHEDULER_HOUR,
    SNIES_SCHEDULER_MAX_INSTANCES,
    SNIES_SCHEDULER_MINUTE,
    SNIES_SCHEDULER_MISFIRE_GRACE_SECONDS,
    SNIES_SCHEDULER_MONTHS,
    SNIES_SCHEDULER_TIMEZONE,
)
from src.pipeline.run_pipeline import main as run_pipeline_main
from src.utils.logger import get_logger, setup_logger


def _run_pipeline_job() -> None:
    logger = get_logger("snies_scheduler")
    logger.info("Iniciando ejecución programada del pipeline.")
    try:
        run_pipeline_main()
    except SystemExit as exc:
        # run_pipeline.main usa sys.exit(1) ante error; aquí lo traducimos
        # a excepción para que APScheduler registre el fallo sin matar el servicio.
        raise RuntimeError(f"Pipeline finalizó con SystemExit: {exc.code}") from exc
    logger.info("Ejecución programada finalizada correctamente.")


def _build_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone=SNIES_SCHEDULER_TIMEZONE)
    trigger = CronTrigger(
        month=SNIES_SCHEDULER_MONTHS,
        day=SNIES_SCHEDULER_DAY,
        hour=SNIES_SCHEDULER_HOUR,
        minute=SNIES_SCHEDULER_MINUTE,
        timezone=SNIES_SCHEDULER_TIMEZONE,
    )

    scheduler.add_job(
        _run_pipeline_job,
        trigger=trigger,
        id="snies_semestral_pipeline",
        name="snies semestral pipeline",
        replace_existing=True,
        coalesce=SNIES_SCHEDULER_COALESCE,
        max_instances=SNIES_SCHEDULER_MAX_INSTANCES,
        misfire_grace_time=SNIES_SCHEDULER_MISFIRE_GRACE_SECONDS,
    )
    return scheduler


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scheduler semestral para SNIES.")
    parser.add_argument(
        "--run-once",
        action="store_true",
        help="Ejecuta una sola vez y termina (sin dejar scheduler en espera).",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    setup_logger("snies_scheduler", log_to_file=True)
    logger = get_logger("snies_scheduler")

    if args.run_once:
        _run_pipeline_job()
        return

    if not SNIES_SCHEDULER_ENABLED:
        logger.warning("SNIES_SCHEDULER_ENABLED=false. Scheduler no iniciado.")
        return

    scheduler = _build_scheduler()
    scheduler.start()
    logger.info(
        "Scheduler iniciado. Cron=%s day=%s %02d:%02d tz=%s",
        SNIES_SCHEDULER_MONTHS,
        SNIES_SCHEDULER_DAY,
        SNIES_SCHEDULER_HOUR,
        SNIES_SCHEDULER_MINUTE,
        SNIES_SCHEDULER_TIMEZONE,
    )

    stop_requested = False

    def _request_stop(signum: int, _frame: object) -> None:
        nonlocal stop_requested
        logger.info("Señal %s recibida, deteniendo scheduler...", signum)
        stop_requested = True

    signal.signal(signal.SIGINT, _request_stop)
    signal.signal(signal.SIGTERM, _request_stop)

    try:
        while not stop_requested:
            time.sleep(1)
    finally:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler detenido.")


if __name__ == "__main__":
    main()
