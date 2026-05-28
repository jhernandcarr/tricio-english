"""Servicio de evaluación: rúbrica con LLM y fallback determinista (demo)."""
from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel

from ..llm.client import LLMBadJSON, LLMUnavailable, llm_client
from ..schemas import ExamFormat, Feedback

_FEEDBACK_SYSTEM = (
    "You are a strict but constructive C1 English speaking examiner. "
    "Score the candidate's response using a B2/C1 oral exam rubric "
    "(task achievement, range, accuracy, discourse management, pronunciation when applicable). "
    "Be specific and actionable; quote exact phrases from the candidate when useful."
)


def _user_prompt(exam_format: ExamFormat, topic: str, question: str,
                 answer: str, mediation_source: Optional[str]) -> str:
    schema = (
        "{\n"
        '  "band_estimate": str,           # e.g. "C1 (low)", "B2 (high)"\n'
        '  "strengths_en": [str, ...],     # 3-5 concrete strengths\n'
        '  "improvements_en": [str, ...],  # 3-5 concrete things to improve\n'
        '  "better_phrasings_en": [str, ...],  # 3-5 lines: original -> better\n'
        '  "grammar_notes_en": [str, ...], # 2-5 grammar/lexis notes\n'
        '  "next_step_en": str             # one sentence: what to practise next\n'
        "}"
    )
    src = f"\nMediation source:\n\"\"\"\n{mediation_source}\n\"\"\"" if mediation_source else ""
    return (
        f"Exam task: {exam_format}.\nTopic: {topic}.\nQuestion: {question}.{src}\n\n"
        f"Candidate's response:\n\"\"\"\n{answer}\n\"\"\"\n\n"
        "Reply with ONE JSON object matching this shape exactly:\n" + schema
    )


class _FeedbackLLMOut(BaseModel):
    band_estimate: str = ""
    strengths_en: list[str] = []
    improvements_en: list[str] = []
    better_phrasings_en: list[str] = []
    grammar_notes_en: list[str] = []
    next_step_en: str = ""


# --------------------------------------------------------------------------- #
# Fallback determinista (demo): heurísticas honestas y útiles.
# --------------------------------------------------------------------------- #

C1_LEXIS = [
    "albeit", "notwithstanding", "by and large", "to bear in mind",
    "a double-edged sword", "to strike a balance", "to take its toll",
    "to gain traction", "the elephant in the room",
]

FILLERS = {"um", "uh", "er", "like", "kind of", "sort of", "basically", "you know", "i mean"}


def _demo_feedback(exam_format: ExamFormat, answer: str) -> Feedback:
    words = re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ']+", answer)
    n = len(words)
    lc = " " + " ".join(w.lower() for w in words) + " "
    rich_hits = sum(1 for term in C1_LEXIS if (" " + term + " ") in lc)
    filler_hits = sum(lc.count(" " + f + " ") for f in FILLERS)
    unique_ratio = (len({w.lower() for w in words}) / n) if n else 0.0

    strengths, improvements, phrasings, grammar = [], [], [], []
    if n >= 180:
        strengths.append("Good length: you sustained the turn long enough to develop your ideas.")
    else:
        improvements.append(f"Aim for a longer turn (you wrote ~{n} words; target 200+).")
    if rich_hits >= 2:
        strengths.append("You used at least a couple of C1-level expressions — keep recycling them.")
    else:
        improvements.append("Force in 2-3 idiomatic C1 expressions (e.g. «a double-edged sword», «to strike a balance»).")
    if unique_ratio >= 0.55:
        strengths.append("Lexical variety is reasonable; you did not over-repeat the same nouns.")
    else:
        improvements.append("You repeat the same words. Use the semantic fields panel to find synonyms.")
    if filler_hits == 0:
        strengths.append("No obvious fillers in the text — good control.")
    else:
        improvements.append(f"You used {filler_hits} fillers/discourse softeners. Replace them with a micro-pause or a connector.")

    phrasings = [
        "«It is important to» → «It is worth emphasising that»",
        "«A lot of people think» → «There is a widespread perception that»",
        "«In my opinion» → «From where I stand,» / «To my mind,»",
    ]
    grammar = [
        "Vary tenses: include a present perfect (recent relevance) and a conditional.",
        "Use at least one inversion («Not only…, but also…») for emphasis.",
        "Avoid starting consecutive sentences with the same connector.",
    ]
    band = "C1 (low)" if rich_hits >= 2 and n >= 180 else "B2 (high)"
    return Feedback(
        band_estimate=band,
        strengths_en=strengths[:5],
        improvements_en=improvements[:5],
        better_phrasings_en=phrasings,
        grammar_notes_en=grammar,
        next_step_en="Re-record this same task in 24h with NO notes and aim for 2 fewer fillers and 2 new C1 expressions.",
        source="demo",
    )


def evaluate(exam_format: ExamFormat, topic: str, question: str,
             answer: str, mediation_source: Optional[str] = None) -> Feedback:
    answer = (answer or "").strip()
    if not answer:
        return Feedback(
            band_estimate="—",
            improvements_en=["No respuesta para evaluar. Escribe o graba algo primero."],
            source="demo",
        )

    if not llm_client.state.available:
        return _demo_feedback(exam_format, answer)

    try:
        out = llm_client.complete_json(
            _FEEDBACK_SYSTEM,
            _user_prompt(exam_format, topic, question, answer, mediation_source),
            _FeedbackLLMOut,
            retries=2,
            max_tokens=1200,
        )
        return Feedback(
            band_estimate=out.band_estimate,
            strengths_en=out.strengths_en,
            improvements_en=out.improvements_en,
            better_phrasings_en=out.better_phrasings_en,
            grammar_notes_en=out.grammar_notes_en,
            next_step_en=out.next_step_en,
            source="llm",
        )
    except (LLMUnavailable, LLMBadJSON, Exception):
        return _demo_feedback(exam_format, answer)
