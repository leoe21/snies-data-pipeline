"""
Configuración centralizada de logging para el pipeline SNIES.
"""

import logging
import sys
from pathlib import Path

from src.config import LOGS_ROOT


def setup_logger(
    name: str = "snies_pipeline",
    level: int = logging.INFO,
    log_to_file: bool = True,
) -> logging.Logger:
    """
    Crea y configura un logger con salida a consola y opcionalmente a archivo.
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(level)
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Consola
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)
    logger.addHandler(console)

    if log_to_file:
        LOGS_ROOT.mkdir(parents=True, exist_ok=True)
        log_file = LOGS_ROOT / f"{name}.log"
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


def get_logger(name: str = "snies_pipeline") -> logging.Logger:
    """Obtiene un logger ya configurado o lo crea."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        return setup_logger(name=name)
    return logger
