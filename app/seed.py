"""Datos semilla: temas de examen y vocabulario base con embeddings.

Solo se inserta si la BD está vacía (idempotente).
"""
from __future__ import annotations

from sqlmodel import Session, select

from .db import Topic, VocabItem, engine
from .services import vocab as vocab_svc

TOPICS: list[tuple[str, str, str]] = [
    # (exam_format, title_en, prompt_en)
    ("monologue", "Social media and public opinion",
     "Talk about how social media is shaping public opinion. Give examples and consider the downsides."),
    ("monologue", "Free higher education",
     "Should university be free for everyone? Argue your view with examples and counter-arguments."),
    ("monologue", "Remote work and cities",
     "Discuss the impact of remote work on cities and local communities."),
    ("monologue", "Bookshops in the digital age",
     "Are traditional bookshops worth saving? Why or why not?"),
    ("dialogue", "Travelling alone vs with friends",
     "Compare and contrast travelling alone and travelling with friends."),
    ("dialogue", "City life vs small town life",
     "Discuss the pros and cons of living in a big city compared to a small town."),
    ("dialogue", "Healthy eating responsibility",
     "Should healthy eating be a personal responsibility or a government concern?"),
    ("mediation", "AI regulation for a non-expert",
     "Summarise a news piece on AI regulation for a friend with no tech background."),
    ("mediation", "Flexible-hours memo",
     "Mediate a workplace memo introducing flexible hours to a colleague."),
]

VOCAB: list[dict] = [
    {"term": "to bear in mind", "meaning_en": "to remember a relevant fact",
     "example_en": "We must bear in mind that opinions vary.", "topic_tag": "argument"},
    {"term": "by and large", "meaning_en": "in general, mostly",
     "example_en": "By and large, the new law has been welcomed.", "topic_tag": "argument"},
    {"term": "a double-edged sword", "meaning_en": "something with clear pros and cons",
     "example_en": "Social media is a double-edged sword.", "topic_tag": "tech"},
    {"term": "to strike a balance", "meaning_en": "to find a compromise",
     "example_en": "We must strike a balance between freedom and safety.", "topic_tag": "society"},
    {"term": "to take its toll on", "meaning_en": "to gradually cause damage",
     "example_en": "Long hours took their toll on his health.", "topic_tag": "work"},
    {"term": "to gain traction", "meaning_en": "to become more accepted",
     "example_en": "The idea is gaining traction with voters.", "topic_tag": "society"},
    {"term": "the elephant in the room", "meaning_en": "an obvious issue everyone avoids",
     "example_en": "Cost is the elephant in the room.", "topic_tag": "argument"},
    {"term": "a far cry from", "meaning_en": "very different from",
     "example_en": "Today's classrooms are a far cry from what I knew.", "topic_tag": "education"},
    {"term": "to set the bar high", "meaning_en": "to establish a high standard",
     "example_en": "The previous winner set the bar high.", "topic_tag": "achievement"},
    {"term": "to think outside the box", "meaning_en": "to think creatively",
     "example_en": "Engineers were forced to think outside the box.", "topic_tag": "creativity"},
    {"term": "to hit the nail on the head", "meaning_en": "to describe exactly what causes a situation",
     "example_en": "Her remark hit the nail on the head.", "topic_tag": "argument"},
    {"term": "to weather the storm", "meaning_en": "to survive a difficult period",
     "example_en": "Small shops struggled to weather the storm.", "topic_tag": "economy"},
    {"term": "in the long run", "meaning_en": "over an extended period of time",
     "example_en": "It will pay off in the long run.", "topic_tag": "time"},
    {"term": "to jump on the bandwagon", "meaning_en": "to join a popular trend",
     "example_en": "Many firms jumped on the AI bandwagon.", "topic_tag": "tech"},
    {"term": "a stumbling block", "meaning_en": "an obstacle",
     "example_en": "Funding remains the main stumbling block.", "topic_tag": "argument"},
    {"term": "to put it bluntly", "meaning_en": "to say plainly",
     "example_en": "To put it bluntly, the plan does not add up.", "topic_tag": "discourse"},
]


def seed_if_empty() -> None:
    """Carga temas y vocabulario solo si la BD está vacía."""
    with Session(engine) as session:
        has_topics = session.exec(select(Topic).limit(1)).first() is not None
        has_vocab = session.exec(select(VocabItem).limit(1)).first() is not None

        if not has_topics:
            for fmt, title, prompt in TOPICS:
                session.add(Topic(exam_format=fmt, title_en=title, prompt_en=prompt))
            session.commit()

        if not has_vocab:
            for v in VOCAB:
                vocab_svc.upsert(
                    session,
                    term=v["term"],
                    meaning_en=v["meaning_en"],
                    example_en=v["example_en"],
                    register=v.get("register", "neutral"),
                    topic_tag=v.get("topic_tag", ""),
                )
