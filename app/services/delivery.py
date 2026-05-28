"""Análisis explicable de speaking: entrega (delivery) y calidad de grabación.

A partir del audio y la transcripción calcula:
  - palabras por minuto (WPM)
  - duración y porcentaje de habla detectada (energía > umbral)
  - pausas largas y muletillas frecuentes (filler words)
  - volumen aproximado, saturación del micrófono, confianza de transcripción
  - fragmentos poco claros (baja confianza por palabra, vía Whisper)

Es una orientación de fluidez y de calidad de grabación, NO un diagnóstico
fonético exacto. La UI lo deja claro.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

import numpy as np

# Muletillas C1 habituales (incluye versiones con apóstrofo Whisper).
FILLERS = {
    "um", "uh", "er", "erm", "uhm", "hmm",
    "like", "you know", "i mean", "kind of", "sort of", "well",
    "basically", "actually", "literally", "honestly", "obviously",
}


@dataclass
class DeliveryMetrics:
    duration_s: float = 0.0
    speech_ratio: float = 0.0          # 0..1
    words_per_minute: float = 0.0
    long_pauses: int = 0
    long_pause_seconds: float = 0.0
    filler_counts: dict[str, int] = field(default_factory=dict)
    filler_total: int = 0
    rms_dbfs: float = -100.0           # volumen medio aproximado (dBFS)
    clipping_ratio: float = 0.0        # 0..1 fracción de muestras saturadas
    transcription_confidence: float = 0.0   # 0..1 a partir de prob. media
    unclear_fragments: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    overall_tip: str = ""


def _load_audio_mono(path: Path) -> tuple[np.ndarray, int]:
    """Carga el audio como float mono con soundfile (fallback) o librosa."""
    try:
        import soundfile as sf  # type: ignore

        data, sr = sf.read(str(path), always_2d=False)
        if hasattr(data, "ndim") and data.ndim > 1:
            data = data.mean(axis=1)
        return data.astype(np.float32, copy=False), int(sr)
    except Exception:
        pass
    # Fallback con librosa si está disponible (acepta webm/ogg/m4a vía ffmpeg).
    try:
        import librosa  # type: ignore

        y, sr = librosa.load(str(path), sr=None, mono=True)
        return y.astype(np.float32, copy=False), int(sr)
    except Exception as e:
        raise RuntimeError(
            f"No se pudo leer el audio ({path.suffix}). "
            f"Instala ffmpeg y/o requirements-ml.txt para formatos comprimidos. Detalle: {e}"
        )


def _frame_energy(y: np.ndarray, sr: int, frame_ms: int = 30) -> tuple[np.ndarray, int]:
    n = max(1, int(sr * frame_ms / 1000))
    if len(y) < n:
        return np.array([float(np.sqrt(np.mean(y * y)) if len(y) else 0.0)]), n
    pad = (-len(y)) % n
    if pad:
        y = np.concatenate([y, np.zeros(pad, dtype=y.dtype)])
    frames = y.reshape(-1, n)
    rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)
    return rms, n


def _detect_long_pauses(rms: np.ndarray, frame_n: int, sr: int,
                       threshold_ratio: float = 0.18,
                       min_pause_s: float = 0.9) -> tuple[int, float, float]:
    """Cuenta pausas largas a partir de la energía por frame.

    Retorna (n_pausas, segundos_totales_en_pausa, ratio_de_habla).
    """
    if rms.size == 0:
        return 0, 0.0, 0.0
    peak = float(np.percentile(rms, 95))
    if peak <= 1e-6:
        return 0, 0.0, 0.0
    speech_mask = rms > (peak * threshold_ratio)
    frame_s = frame_n / sr
    speech_ratio = float(speech_mask.mean())

    n_pauses, total_pause_s = 0, 0.0
    run = 0
    for is_speech in np.concatenate([speech_mask, [True]]):
        if not is_speech:
            run += 1
        else:
            if run > 0:
                run_s = run * frame_s
                if run_s >= min_pause_s:
                    n_pauses += 1
                    total_pause_s += run_s
                run = 0
    return n_pauses, total_pause_s, speech_ratio


def _count_fillers(text: str) -> tuple[dict[str, int], int]:
    """Cuenta muletillas (uni y bigramas) tokenizando palabras (ignora puntuación)."""
    import re as _re

    tokens = _re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ']+", text.lower())
    lc = " " + " ".join(tokens) + " "
    counts: dict[str, int] = {}
    # Bigramas primero (para no contar palabras de un bigrama por separado).
    for f in [f for f in FILLERS if " " in f]:
        n = lc.count(" " + f + " ")
        if n:
            counts[f] = n
            lc = lc.replace(" " + f + " ", " ")
    for f in [f for f in FILLERS if " " not in f]:
        n = lc.count(" " + f + " ")
        if n:
            counts[f] = counts.get(f, 0) + n
    total = sum(counts.values())
    return counts, total


def _build_unclear_fragments(words: Iterable, max_fragments: int = 5) -> list[str]:
    """Agrupa palabras consecutivas con baja confianza en fragmentos cortos."""
    frags: list[str] = []
    buf: list[str] = []
    for w in words:
        if w.probability < 0.55:
            buf.append(w.word.strip())
        else:
            if buf:
                frags.append(" ".join(b for b in buf if b))
                buf = []
        if len(frags) >= max_fragments:
            break
    if buf and len(frags) < max_fragments:
        frags.append(" ".join(b for b in buf if b))
    return [f for f in frags if f]


def analyze(audio_path: Optional[Path], transcription_text: str,
            words: Optional[list] = None, duration_hint: float = 0.0,
            avg_logprob: float = 0.0) -> DeliveryMetrics:
    """Punto de entrada del analizador. Tolera la ausencia de audio o palabras."""
    m = DeliveryMetrics()

    # Métricas de audio (si existe el fichero).
    if audio_path is not None:
        try:
            y, sr = _load_audio_mono(audio_path)
        except Exception as e:
            m.notes.append(str(e))
            y, sr = np.zeros(1, dtype=np.float32), 16000

        if y.size > 1:
            m.duration_s = round(len(y) / sr, 2)
            rms_global = float(np.sqrt(np.mean(y * y) + 1e-12))
            m.rms_dbfs = round(20 * float(np.log10(max(rms_global, 1e-6))), 1)
            m.clipping_ratio = round(float(np.mean(np.abs(y) > 0.985)), 4)

            rms, frame_n = _frame_energy(y, sr)
            n_p, t_p, sr_ratio = _detect_long_pauses(rms, frame_n, sr)
            m.long_pauses = n_p
            m.long_pause_seconds = round(t_p, 2)
            m.speech_ratio = round(sr_ratio, 3)

    if m.duration_s == 0.0 and duration_hint:
        m.duration_s = round(duration_hint, 2)

    # WPM
    word_count = len([w for w in transcription_text.split() if w.strip()])
    if m.duration_s > 0:
        speech_seconds = m.duration_s * (m.speech_ratio if m.speech_ratio else 1.0)
        if speech_seconds <= 0:
            speech_seconds = m.duration_s
        m.words_per_minute = round(word_count / (speech_seconds / 60.0), 1) if speech_seconds else 0.0

    # Muletillas
    counts, total = _count_fillers(transcription_text)
    m.filler_counts = counts
    m.filler_total = total

    # Confianza de transcripción (a partir de prob. por palabra o avg_logprob).
    if words:
        m.transcription_confidence = round(float(np.mean([w.probability for w in words])), 3)
        m.unclear_fragments = _build_unclear_fragments(words)
    elif avg_logprob:
        # avg_logprob ~ [-1.5, 0]; lo mapeamos a [0, 1] de forma orientativa.
        m.transcription_confidence = round(max(0.0, min(1.0, 1.0 + avg_logprob / 1.5)), 3)

    # Avisos honestos
    if m.clipping_ratio > 0.01:
        m.notes.append("Saturación del micrófono detectada: aléjate del micro o baja la ganancia.")
    if m.rms_dbfs < -45:
        m.notes.append("Volumen bajo: acércate al micrófono o sube la ganancia.")
    if 0 < m.speech_ratio < 0.4:
        m.notes.append("Más de la mitad del audio es silencio: intenta no dejar pausas tan largas.")
    if m.transcription_confidence and m.transcription_confidence < 0.6:
        m.notes.append("Confianza de transcripción baja: la grabación puede tener ruido o pronunciación poco clara.")

    # Consejo orientativo (no diagnóstico)
    if m.words_per_minute and m.words_per_minute < 110:
        m.overall_tip = "Tu ritmo es lento para un C1 (110-160 WPM es razonable). Practica encadenando ideas con conectores."
    elif m.words_per_minute and m.words_per_minute > 180:
        m.overall_tip = "Hablas muy rápido: cuesta seguirte. Marca más las pausas entre ideas."
    elif m.filler_total >= max(3, word_count // 30):
        m.overall_tip = "Cuidado con las muletillas: sustitúyelas por una micropausa o un conector."
    else:
        m.overall_tip = "Entrega general razonable. Sigue trabajando precisión léxica y entonación."

    return m
