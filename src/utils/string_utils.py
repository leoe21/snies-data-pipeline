"""
Utilidades para normalización de cadenas y mapeo título → carpeta/nombre de archivo.
"""

import re
from typing import Optional, Tuple

# Mapeo de fragmentos en title a nombre de carpeta (slug)
TITLE_TO_FOLDER = {
    "estudiantes admitidos": "estudiantes_admitidos",
    "estudiantes inscritos": "estudiantes_inscritos",
    "docentes": "docentes",
    "estudiantes matriculados en primer curso": "estudiantes_matriculados_en_primer_curso",
    "estudiantes matriculados": "estudiantes_matriculados",
    "administrativos": "administrativos",
    "estudiantes graduados": "estudiantes_graduados",
    "metadatos": "metadatos_bases_consolidadas",
    "bases consolidadas": "metadatos_bases_consolidadas",
}


def normalize_title_for_mapping(title: str) -> str:
    """Normaliza el título para búsqueda en el mapeo (minúsculas, sin 'Ir a ', espacios colapsados)."""
    if not title or not isinstance(title, str):
        return ""
    t = title.strip().lower()
    for prefix in ("ir a ", "ir a"):
        if t.startswith(prefix):
            t = t[len(prefix) :].strip()
            break
    t = re.sub(r"\s+", " ", t)  # doble espacio en portal ej: "Estudiantes  Admitidos"
    return t


def extract_year_from_title(title: str) -> Optional[str]:
    """Extrae el año (4 dígitos) del título. Ej: 'Ir a Docentes 2024' -> '2024'."""
    if not title:
        return None
    match = re.search(r"\b(20\d{2})\b", title)
    return match.group(1) if match else None


def title_to_folder(title: str) -> Optional[str]:
    """
    Determina la carpeta de descarga a partir del title.
    Ej: 'Ir a Docentes 2024' -> 'docentes'
    """
    normalized = normalize_title_for_mapping(title)
    if not normalized:
        return None
    for key, folder in TITLE_TO_FOLDER.items():
        if key in normalized:
            return folder
    return None


def title_to_dataset_type_slug(title: str) -> Optional[str]:
    """
    Devuelve el slug del tipo de dataset (para nombre de archivo).
    Coincide con el nombre de la carpeta.
    """
    return title_to_folder(title)


def build_filename(title: str, extension: str = "xlsx") -> Optional[str]:
    """
    Construye el nombre del archivo: año_tipo.<extension>
    Ej: 'Ir a Docentes 2024' -> '2024_docentes.xlsx'
    """
    year = extract_year_from_title(title)
    folder = title_to_folder(title)
    if not year or not folder:
        return None
    ext = (extension or "xlsx").lstrip(".").lower()
    return f"{year}_{folder}.{ext}"
