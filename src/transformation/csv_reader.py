"""
Lectura de archivos CSV en staging (pandas).
"""

from pathlib import Path
from typing import Optional, Iterable

import pandas as pd
import unicodedata

from src.utils.logger import get_logger

logger = get_logger(__name__)

DEFAULT_HEADER_MARKERS = [
    "CÓDIGO DE LA INSTITUCIÓN",
    "CODIGO DE LA INSTITUCION",
    "CÓDIGO SNIES DEL PROGRAMA",
    "CODIGO SNIES DEL PROGRAMA",
    "INSTITUCIÓN DE EDUCACIÓN SUPERIOR",
    "INSTITUCION DE EDUCACION SUPERIOR",
]


def _norm_text(s: str) -> str:
    s = (s or "").strip()
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return " ".join(s.lower().split())


def _detect_header_row_from_dataframe(df_preview: pd.DataFrame, markers: list[str]) -> int:
    norm_markers = [_norm_text(m) for m in markers]
    best_idx = 0
    best_score = -1

    # Buscar una fila que "parezca cabecera" por presencia de múltiples marcadores.
    for i in range(min(len(df_preview), 120)):
        row = df_preview.iloc[i]
        cells = [_norm_text(str(v)) for v in row.tolist() if pd.notna(v) and str(v).strip()]
        if not cells:
            continue
        row_text = " | ".join(cells)
        score = sum(1 for m in norm_markers if m and m in row_text)

        # Bonus por tokens típicos de cabecera en matriculados.
        if "ies padre" in row_text:
            score += 2
        if "sector ies" in row_text:
            score += 1
        if "semestre" in row_text:
            score += 1
        if "ano" in row_text or "año" in row_text:
            score += 1

        if score > best_score:
            best_score = score
            best_idx = i

    return best_idx if best_score > 0 else 0


def detect_header_row_in_csv(path: Path, markers: Optional[Iterable[str]] = None) -> tuple[int, str]:
    """
    Detecta la fila (0-based) donde empieza la tabla real dentro de un CSV staging.
    Esto es necesario porque muchos Excels traen títulos/leyendas arriba, y al convertir a CSV
    esas líneas quedan antes de la cabecera de columnas.

    Retorna: (header_row_index, encoding_usado)
    Si no se detecta, retorna (0, encoding).
    """
    markers = list(markers or DEFAULT_HEADER_MARKERS)

    for enc in ("utf-8", "latin-1"):
        try:
            preview = pd.read_csv(
                path,
                dtype=str,
                encoding=enc,
                header=None,
                engine="python",
                nrows=120,
                on_bad_lines="skip",
            )
            return _detect_header_row_from_dataframe(preview, markers), enc
        except UnicodeDecodeError:
            continue
        except Exception:
            continue

    preview = pd.read_csv(
        path,
        dtype=str,
        encoding="utf-8",
        encoding_errors="replace",
        header=None,
        engine="python",
        nrows=120,
        on_bad_lines="skip",
    )
    return _detect_header_row_from_dataframe(preview, markers), "utf-8"


def read_staging_csv(path: Path, dtype: Optional[dict] = None) -> pd.DataFrame:
    """
    Lee un CSV generado desde Excel.
    Soporta archivos con preámbulo (títulos/leyendas) detectando la fila de cabecera.
    """
    try:
        header_row, enc = detect_header_row_in_csv(path)
        df = pd.read_csv(path, dtype=dtype, encoding=enc, skiprows=header_row)
        logger.info("Leídas %d filas de %s", len(df), path.name)
        return df
    except UnicodeDecodeError:
        # Fallback común en Windows/Excels antiguos
        header_row, _ = detect_header_row_in_csv(path)
        df = pd.read_csv(path, dtype=dtype, encoding="latin-1", skiprows=header_row)
        logger.info("Leídas %d filas de %s (latin-1)", len(df), path.name)
        return df
    except Exception as e:
        logger.exception("Error leyendo CSV %s: %s", path, e)
        raise

