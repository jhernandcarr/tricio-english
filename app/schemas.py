"""Esquemas Pydantic compartidos entre API, LLM y servicios."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

ExamFormat = Literal["monologue", "dialogue", "mediation"]


class VocabEntry(BaseModel):
    term: str
    meaning_en: str
    example_en: str
    register: str = "neutral"


class SemanticField(BaseModel):
    """Campo semántico de una palabra/idea clave con sinónimos y matices."""
    headword: str
    synonyms: list[str] = Field(default_factory=list)
    nuance_en: str = ""
    example_en: str = ""


class TrainerSession(BaseModel):
    """Material generado para una sesión de Trainer."""
    exam_format: ExamFormat
    topic: str
    question_en: str
    ideas_en: list[str] = Field(default_factory=list)
    key_vocab: list[VocabEntry] = Field(default_factory=list)
    connectors_en: list[str] = Field(default_factory=list)
    advanced_structures_en: list[str] = Field(default_factory=list)
    model_answer_en: str = ""
    followup_questions_en: list[str] = Field(default_factory=list)
    semantic_fields: list[SemanticField] = Field(default_factory=list)
    # Solo diálogo: turnos de ejemplo examinador/alumno.
    dialogue_turns: list[dict] = Field(default_factory=list)
    # Solo mediación: texto fuente usado.
    mediation_source: str = ""
    source: str = "demo"  # "llm" o "demo"


class TrainerRequest(BaseModel):
    exam_format: ExamFormat = "monologue"
    topic: Optional[str] = None
    mediation_source: Optional[str] = None


class EvaluateTextRequest(BaseModel):
    exam_format: ExamFormat = "monologue"
    topic: str = ""
    question: str = ""
    answer: str
    mediation_source: Optional[str] = None


class Feedback(BaseModel):
    band_estimate: str = ""          # estimación orientativa (p. ej. "B2-C1")
    strengths_en: list[str] = Field(default_factory=list)
    improvements_en: list[str] = Field(default_factory=list)
    better_phrasings_en: list[str] = Field(default_factory=list)
    grammar_notes_en: list[str] = Field(default_factory=list)
    next_step_en: str = ""
    source: str = "demo"


class AudioRequest(BaseModel):
    """Genera audio a partir de un texto (modelo + follow-ups)."""
    text: str
    followup_questions_en: list[str] = Field(default_factory=list)
