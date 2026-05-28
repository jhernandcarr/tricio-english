"""Servicio Trainer: genera la sesión de práctica (monólogo / diálogo / mediación).

Si hay LLM disponible se usa con salida JSON validada; si no, se cae a un
generador determinista que produce material C1 coherente para que TODO el flujo
(audios, PDF, evaluación) funcione en modo demostración.
"""
from __future__ import annotations

import hashlib
import random
from typing import Optional

from pydantic import BaseModel

from ..llm.client import LLMBadJSON, LLMUnavailable, llm_client
from ..schemas import (
    ExamFormat,
    SemanticField,
    TrainerSession,
    VocabEntry,
)

DEFAULT_TOPICS: dict[ExamFormat, list[str]] = {
    "monologue": [
        "The role of social media in shaping public opinion",
        "Should higher education be free for everyone?",
        "The impact of remote work on cities and communities",
        "Are traditional bookshops worth saving in the digital age?",
        "How can individuals contribute to fighting climate change?",
    ],
    "dialogue": [
        "Travelling alone vs travelling with friends",
        "Living in a big city vs a small town",
        "The pros and cons of working from home",
        "Is technology making us more or less sociable?",
        "Healthy eating: personal responsibility or government issue?",
    ],
    "mediation": [
        "Summarise a news article on AI regulation for a non-expert friend",
        "Explain a report on bilingual education to a sceptical parent",
        "Mediate a workplace memo about a new flexible-hours policy",
        "Translate the gist of a tourism brochure for a visiting relative",
    ],
}

CONNECTORS = [
    "On the one hand… on the other hand",
    "What is more,",
    "That being said,",
    "By and large,",
    "Strikingly,",
    "It goes without saying that",
    "Far from being trivial,",
    "Granted, … nevertheless,",
]

ADV_STRUCTURES = [
    "Cleft sentence: «What strikes me most is…»",
    "Inversion: «Not only does X… but it also…»",
    "Concessive clause: «Notwithstanding the obvious drawbacks, …»",
    "Hypothetical: «Were we to consider…, we would find that…»",
    "Nominalisation: «The widespread reliance on…»",
    "Reduced relative: «Anyone hoping to master speaking…»",
]


def _seed_from_topic(topic: str, exam_format: str) -> int:
    digest = hashlib.md5(f"{exam_format}|{topic}".encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


def _pick_topic(exam_format: ExamFormat, topic: Optional[str]) -> str:
    if topic and topic.strip():
        return topic.strip()
    return random.choice(DEFAULT_TOPICS[exam_format])


# --------------------------------------------------------------------------- #
# Generador determinista (modo demostración)
# --------------------------------------------------------------------------- #

def _demo_session(
    exam_format: ExamFormat,
    topic: str,
    mediation_source: Optional[str] = None,
) -> TrainerSession:
    rng = random.Random(_seed_from_topic(topic, exam_format))

    question = {
        "monologue": (
            f"Talk for about 3-4 minutes about the following topic: «{topic}». "
            "Give your personal opinion, support it with examples, and consider "
            "at least one counter-argument."
        ),
        "dialogue": (
            f"Have a 5-minute conversation about «{topic}». You will be expected "
            "to defend a position, listen to the examiner and react to follow-ups."
        ),
        "mediation": (
            f"Read the source text below and mediate it for an audience that is "
            f"unfamiliar with the topic. Task focus: {topic}."
        ),
    }[exam_format]

    ideas = [
        f"Frame the issue: why «{topic}» matters here and now.",
        "Give a concrete personal example (anecdote, observation, statistic).",
        "Acknowledge a counter-argument and refute it briefly.",
        "Zoom out: long-term implications and what you would do about it.",
        "Close with a memorable takeaway sentence.",
    ]

    vocab_pool = [
        ("a double-edged sword", "something with both clear benefits and drawbacks",
         "Smartphones are very much a double-edged sword in the classroom."),
        ("to bear in mind", "to remember a relevant fact",
         "We must bear in mind that not everyone has the same opportunities."),
        ("by and large", "in general, mostly",
         "By and large, the changes have been welcomed."),
        ("a matter of debate", "an issue people disagree about",
         "Whether this works long-term is still a matter of debate."),
        ("to take its toll on", "to cause damage gradually",
         "The pandemic has taken its toll on small businesses."),
        ("to gain traction", "to start being widely accepted",
         "The idea is finally gaining traction among policymakers."),
        ("the elephant in the room", "an obvious issue everyone avoids",
         "Cost is the elephant in the room here."),
        ("to strike a balance", "to find a compromise",
         "We need to strike a balance between freedom and safety."),
    ]
    rng.shuffle(vocab_pool)
    key_vocab = [
        VocabEntry(term=t, meaning_en=m, example_en=e, register="neutral")
        for t, m, e in vocab_pool[:6]
    ]

    connectors = rng.sample(CONNECTORS, k=5)
    structures = rng.sample(ADV_STRUCTURES, k=4)

    if exam_format == "mediation":
        src = (mediation_source or "").strip() or (
            "The original source has not been provided. Imagine a 300-word "
            "article summarising recent developments in the topic, with one "
            "expert quote and two statistics."
        )
        model_answer = (
            f"The text I have just read deals with {topic}. In essence, the author "
            f"argues that this matter is far from settled, and offers two main "
            f"reasons for it. The first one is that, by and large, the consequences "
            f"are felt unevenly across society; the second is that the trade-offs "
            f"involved are easy to overlook. To put it in plain terms for someone "
            f"unfamiliar with the topic, the takeaway is that we should not jump "
            f"to conclusions and that striking a balance, rather than picking a "
            f"side, is probably the most sensible course of action."
        )
    else:
        src = ""
        model_answer = (
            f"What strikes me most about «{topic}» is how easily it polarises the "
            "conversation. On the one hand, there is a strong case for change; on "
            "the other, dismissing the status quo out of hand would be unwise. "
            "Take, for instance, my own experience: I have seen first-hand how a "
            "small adjustment can take its toll on people who depend on the "
            "current arrangement. Granted, the upside is undeniable; nevertheless, "
            "the elephant in the room is who bears the cost. All in all, rather "
            "than choosing one extreme, we should strike a balance — and, more "
            "importantly, bear in mind that any policy worth defending must be "
            "judged by its long-term effects, not its short-term appeal."
        )

    followups = [
        f"Could you give a concrete example related to «{topic}»?",
        "What would you say to someone who disagrees with you?",
        "How has your view on this changed over the past few years?",
        "Is there a policy or habit you would change tomorrow?",
    ]

    semantic_fields = [
        SemanticField(
            headword="important",
            synonyms=["significant", "pivotal", "far-reaching", "consequential"],
            nuance_en=(
                "«Pivotal» suggests a turning point; «far-reaching» highlights "
                "broad consequences; «consequential» is formal and evaluative."
            ),
            example_en=(
                "This is a far-reaching change whose pivotal consequences will "
                "only become clear in a decade."
            ),
        ),
        SemanticField(
            headword="problem",
            synonyms=["issue", "challenge", "drawback", "stumbling block", "predicament"],
            nuance_en=(
                "«Challenge» frames it positively; «drawback» is mild; "
                "«predicament» implies a dilemma without an easy way out."
            ),
            example_en=(
                "The main stumbling block is funding; beyond that, the predicament "
                "we find ourselves in calls for creative solutions."
            ),
        ),
    ]

    turns: list[dict] = []
    if exam_format == "dialogue":
        turns = [
            {"speaker": "examiner",
             "text": f"Let's talk about «{topic}». What's your take, broadly speaking?"},
            {"speaker": "candidate",
             "text": "Broadly speaking, I tend to fall on the cautious side. There "
                     "is real value in the change, but the trade-offs deserve more "
                     "scrutiny than they usually get."},
            {"speaker": "examiner",
             "text": "Could you give me a concrete example?"},
            {"speaker": "candidate",
             "text": "Sure — take my own neighbourhood. What started as a small "
                     "tweak ended up reshaping people's daily routines, and not "
                     "everyone could keep up."},
            {"speaker": "examiner",
             "text": "Some would say you are being overly conservative. How would "
                     "you respond?"},
            {"speaker": "candidate",
             "text": "I'd push back gently: being cautious is not the same as "
                     "being against progress. It's about asking who bears the cost."},
        ]

    return TrainerSession(
        exam_format=exam_format,
        topic=topic,
        question_en=question,
        ideas_en=ideas,
        key_vocab=key_vocab,
        connectors_en=connectors,
        advanced_structures_en=structures,
        model_answer_en=model_answer,
        followup_questions_en=followups,
        semantic_fields=semantic_fields,
        dialogue_turns=turns,
        mediation_source=src,
        source="demo",
    )


# --------------------------------------------------------------------------- #
# Camino LLM
# --------------------------------------------------------------------------- #

_TRAINER_SYSTEM = (
    "You are an expert C1 English speaking coach for Spanish-speaking students. "
    "You produce structured study material for one exam task at a time. "
    "Write all student-facing content in natural, idiomatic British English at C1 "
    "level. Avoid clichés, avoid memorisable templates, and prefer concrete, "
    "specific phrasing over vague generalities."
)


def _trainer_user_prompt(
    exam_format: ExamFormat,
    topic: str,
    mediation_source: Optional[str],
) -> str:
    schema_hint = (
        "{\n"
        '  "question_en": str,\n'
        '  "ideas_en": [str, ...]              # 4-6 ideas concretas para desarrollar,\n'
        '  "key_vocab": [{"term": str, "meaning_en": str, "example_en": str, "register": str}, ...]  # 6-8,\n'
        '  "connectors_en": [str, ...]          # 5-7 conectores avanzados,\n'
        '  "advanced_structures_en": [str, ...] # 4-6 estructuras (cleft, inversión, etc.) con ejemplo,\n'
        '  "model_answer_en": str,              # respuesta modelo natural y argumentada (180-260 palabras),\n'
        '  "followup_questions_en": [str, ...], # 4 preguntas de seguimiento del examinador,\n'
        '  "semantic_fields": [{"headword": str, "synonyms": [str, ...], "nuance_en": str, "example_en": str}, ...]  # 2-3 campos,\n'
        '  "dialogue_turns": [{"speaker": "examiner"|"candidate", "text": str}, ...]  # solo si dialogue, 6-8 turnos\n'
        "}"
    )

    extras = ""
    if exam_format == "mediation":
        src = (mediation_source or "").strip()
        extras = (
            "\nThis is a MEDIATION task. The source text the student must mediate is:\n"
            f"\"\"\"\n{src or '[the user did not provide a source — invent a short, plausible 250-word source about the topic and include it implicitly in the model answer]'}\n\"\"\"\n"
            "The model answer must read like an oral mediation: introduce, summarise the "
            "gist, highlight 2-3 key points, and adapt for a non-expert audience."
        )
    elif exam_format == "dialogue":
        extras = (
            "\nThis is a 1-to-1 DIALOGUE simulation. Produce dialogue_turns alternating "
            "examiner/candidate, with realistic follow-ups."
        )

    return (
        f"Exam task: {exam_format}.\nTopic: {topic}.{extras}\n\n"
        "Generate the study material as a single JSON object matching this shape "
        "(field names and types must be exact):\n" + schema_hint
    )


class _TrainerLLMOutput(BaseModel):
    # Modelo de validación interno: campos opcionales para tolerar variaciones.
    question_en: str = ""
    ideas_en: list[str] = []
    key_vocab: list[dict] = []
    connectors_en: list[str] = []
    advanced_structures_en: list[str] = []
    model_answer_en: str = ""
    followup_questions_en: list[str] = []
    semantic_fields: list[dict] = []
    dialogue_turns: list[dict] = []


def generate_session(
    exam_format: ExamFormat,
    topic: Optional[str] = None,
    mediation_source: Optional[str] = None,
) -> TrainerSession:
    """Punto de entrada del servicio Trainer."""
    chosen_topic = _pick_topic(exam_format, topic)

    if not llm_client.state.available:
        return _demo_session(exam_format, chosen_topic, mediation_source)

    try:
        out = llm_client.complete_json(
            _TRAINER_SYSTEM,
            _trainer_user_prompt(exam_format, chosen_topic, mediation_source),
            _TrainerLLMOutput,
            retries=2,
            max_tokens=1600,
        )
    except (LLMUnavailable, LLMBadJSON, Exception):
        # Cualquier fallo cae a demo: la app sigue siendo usable.
        return _demo_session(exam_format, chosen_topic, mediation_source)

    vocab = []
    for v in out.key_vocab[:10]:
        try:
            vocab.append(VocabEntry(
                term=str(v.get("term", "")).strip(),
                meaning_en=str(v.get("meaning_en", "")).strip(),
                example_en=str(v.get("example_en", "")).strip(),
                register=str(v.get("register", "neutral")).strip() or "neutral",
            ))
        except Exception:
            continue
    fields = []
    for s in out.semantic_fields[:4]:
        try:
            fields.append(SemanticField(
                headword=str(s.get("headword", "")).strip(),
                synonyms=[str(x) for x in s.get("synonyms", []) if x],
                nuance_en=str(s.get("nuance_en", "")).strip(),
                example_en=str(s.get("example_en", "")).strip(),
            ))
        except Exception:
            continue

    return TrainerSession(
        exam_format=exam_format,
        topic=chosen_topic,
        question_en=out.question_en or f"Talk about: {chosen_topic}",
        ideas_en=out.ideas_en[:8],
        key_vocab=vocab or _demo_session(exam_format, chosen_topic).key_vocab,
        connectors_en=out.connectors_en[:8] or CONNECTORS[:5],
        advanced_structures_en=out.advanced_structures_en[:8] or ADV_STRUCTURES[:4],
        model_answer_en=out.model_answer_en,
        followup_questions_en=out.followup_questions_en[:6],
        semantic_fields=fields,
        dialogue_turns=out.dialogue_turns if exam_format == "dialogue" else [],
        mediation_source=(mediation_source or "").strip(),
        source="llm",
    )
