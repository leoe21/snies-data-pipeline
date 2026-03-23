"""
Modelos SQLAlchemy del pipeline SNIES.
Fuente de verdad del esquema para control de descargas y, opcionalmente, para Alembic autogenerate.

Las tablas analíticas (snies_docentes, snies_estudiantes_*, etc.) se crean en runtime
con pandas.to_sql() desde los Excel; no se definen aquí.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import Integer, Text, DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base declarativa para todos los modelos."""


class GetResourceId(Base):
    """
    Control de recursos descargados del portal SNIES.
    Un registro por cada enlace (href) extraído; download=0 pendiente, download=1 ya descargado.
    """

    __tablename__ = "get_resource_id"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    href: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    title: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    download: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    add_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        server_default=func.current_timestamp(),
        nullable=True,
    )
    update_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=True,
    )

    def __repr__(self) -> str:
        return f"GetResourceId(href={self.href!r}, download={self.download})"


class ResourceArtifact(Base):
    """
    Estado por artefacto local (raw Excel -> staging CSV -> carga).
    Se identifica principalmente por la ruta local del archivo raw.
    """

    __tablename__ = "resource_artifacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_type: Mapped[str] = mapped_column(Text, nullable=False)
    year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    raw_path: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    raw_hash: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    csv_root: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    csv_converted: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")

    add_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        server_default=func.current_timestamp(),
        nullable=True,
    )
    update_date: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
        nullable=True,
    )

    def __repr__(self) -> str:
        return f"ResourceArtifact(dataset_type={self.dataset_type!r}, raw_path={self.raw_path!r}, csv_converted={self.csv_converted})"
