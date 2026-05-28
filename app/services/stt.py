"""Speech-to-Text con faster-whisper (importación perezosa).

El modelo se descarga al primer uso (avisado en la UI). Si faster-whisper no
está instalado, devolvemos una transcripción vacía con un aviso para que el
flujo de Practice no se rompa.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from ..config import settings

# Modelo singleton (perezoso) para no recargarlo en cada petición.
_model = None
_model_load_error: Optional[str] = None


def _load_model():
    global _model, _model_load_error
    if _model is not None or _model_load_error is not None:
        return _model
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except Exception as e:
        _model_load_error = f"faster-whisper no está instalado ({e}). Instálalo con: pip install -r requirements-ml.txt"
        return None
    try:
        _model = WhisperModel(
            settings.whisper_model,
            device=settings.whisper_device,
            compute_type=settings.whisper_compute_type,
        )
    except Exception as e:
        _model_load_error = f"No se pudo cargar el modelo Whisper «{settings.whisper_model}»: {e}"
        return None
    return _model


@dataclass
class WordTiming:
    word: str
    start: float
    end: float
    probability: float


@dataclass
class Transcription:
    text: str = ""
    language: str = ""
    duration_s: float = 0.0
    words: list[WordTiming] = field(default_factory=list)
    avg_logprob: float = 0.0
    available: bool = True
    note: str = ""

    @property
    def avg_word_probability(self) -> float:
        if not self.words:
            return 0.0
        return sum(w.probability for w in self.words) / len(self.words)

    @property
    def low_confidence_words(self) -> list[WordTiming]:
        return [w for w in self.words if w.probability < 0.55]


def transcribe(audio_path: Path) -> Transcription:
    """Transcribe un archivo de audio local. Nunca lanza; informa con `available`."""
    model = _load_model()
    if model is None:
        return Transcription(available=False, note=_model_load_error or "STT no disponible")

    try:
        segments_iter, info = model.transcribe(
            str(audio_path),
            language=settings.whisper_language,
            word_timestamps=True,
            vad_filter=True,
        )
        segments = list(segments_iter)
    except Exception as e:
        return Transcription(available=False, note=f"Error al transcribir: {e}")

    text_parts: list[str] = []
    words: list[WordTiming] = []
    logprobs: list[float] = []
    for seg in segments:
        text_parts.append((seg.text or "").strip())
        logprobs.append(getattr(seg, "avg_logprob", 0.0) or 0.0)
        for w in (getattr(seg, "words", None) or []):
            if w.word is None:
                continue
            words.append(WordTiming(
                word=str(w.word).strip(),
                start=float(w.start or 0.0),
                end=float(w.end or 0.0),
                probability=float(getattr(w, "probability", 0.0) or 0.0),
            ))

    return Transcription(
        text=" ".join(p for p in text_parts if p).strip(),
        language=getattr(info, "language", settings.whisper_language) or settings.whisper_language,
        duration_s=float(getattr(info, "duration", 0.0) or 0.0),
        words=words,
        avg_logprob=sum(logprobs) / len(logprobs) if logprobs else 0.0,
        available=True,
    )
