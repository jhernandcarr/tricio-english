"""Text-to-Speech con edge-tts. Genera MP3 sin API key.

Expone dos rutinas: listening (ritmo normal) y pronunciación (ritmo lento).
La generación es async; los endpoints la envuelven con asyncio.run.
"""
from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from typing import Iterable

from ..config import GENERATED_DIR, settings


def _output_path(text: str, kind: str, rate: str) -> Path:
    digest = hashlib.sha1(f"{kind}|{rate}|{settings.tts_voice}|{text}".encode("utf-8")).hexdigest()[:16]
    return GENERATED_DIR / f"{kind}_{digest}.mp3"


def _compose_text(text: str, followups: Iterable[str]) -> str:
    """Junta el modelo y las preguntas de seguimiento con pausas naturales."""
    body = text.strip()
    fups = [f.strip() for f in followups if f and f.strip()]
    if fups:
        body += "\n\nAnd now, some follow-up questions to practise.\n"
        body += "\n".join(f"Question {i + 1}: {q}" for i, q in enumerate(fups))
    return body


async def _synthesize_async(text: str, rate: str, out_path: Path) -> None:
    # Import perezoso: solo si se pide audio.
    import edge_tts  # type: ignore

    communicate = edge_tts.Communicate(text=text, voice=settings.tts_voice, rate=rate)
    await communicate.save(str(out_path))


def synthesize(text: str, kind: str = "listening",
               followups: Iterable[str] = ()) -> Path:
    """Sincrónica: genera el MP3 y devuelve la ruta. Cachea por hash."""
    rate = settings.tts_listening_rate if kind == "listening" else settings.tts_pronunciation_rate
    body = _compose_text(text, followups)
    out = _output_path(body, kind, rate)
    if out.exists() and out.stat().st_size > 0:
        return out
    asyncio.run(_synthesize_async(body, rate, out))
    return out
