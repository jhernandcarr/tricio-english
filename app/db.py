"""Capa de base de datos: SQLite + SQLModel. Sin servidores externos.

Los embeddings de vocabulario se guardan como JSON (lista de floats) en una
columna de texto; la similitud coseno se calcula en Python con numpy.
"""
from __future__ import annotations

import json
from typing import Iterator, Optional

from sqlmodel import Field, Session, SQLModel, create_engine

from .config import settings

engine = create_engine(
    settings.database_url,
    echo=False,
    connect_args={"check_same_thread": False},
)


class Topic(SQLModel, table=True):
    """Tema de examen para monólogo/diálogo/mediación."""

    id: Optional[int] = Field(default=None, primary_key=True)
    exam_format: str = Field(index=True)  # monologue | dialogue | mediation
    title_en: str
    prompt_en: str  # enunciado/pregunta de examen en inglés
    level: str = "C1"


class VocabItem(SQLModel, table=True):
    """Pieza de vocabulario con embedding para búsqueda semántica."""

    id: Optional[int] = Field(default=None, primary_key=True)
    term: str = Field(index=True)
    meaning_en: str
    example_en: str
    register: str = "neutral"  # formal | neutral | informal
    topic_tag: str = ""
    embedding_json: str = ""  # lista JSON de floats

    def set_embedding(self, vec: list[float]) -> None:
        self.embedding_json = json.dumps([round(float(x), 6) for x in vec])

    def get_embedding(self) -> list[float]:
        if not self.embedding_json:
            return []
        return json.loads(self.embedding_json)


def init_db() -> None:
    """Crea las tablas si no existen."""
    SQLModel.metadata.create_all(engine)


def get_session() -> Iterator[Session]:
    """Dependencia FastAPI: una sesión por petición."""
    with Session(engine) as session:
        yield session
