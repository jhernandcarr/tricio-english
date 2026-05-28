"""Tests de las métricas de speaking (entrega): WPM, pausas, % habla, muletillas."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

from app.services import delivery as d


def _write_speech_silence_wave(tmp_path: Path, segments_s: list[tuple[float, bool]],
                                sr: int = 16000) -> Path:
    """Construye un WAV alternando «habla» (ruido rosa moderado) y silencio.

    segments_s: lista de (duración_seg, hay_habla).
    """
    rng = np.random.default_rng(42)
    parts = []
    for dur, speech in segments_s:
        n = int(sr * dur)
        if speech:
            x = 0.25 * rng.standard_normal(n).astype(np.float32)
        else:
            x = np.zeros(n, dtype=np.float32)
        parts.append(x)
    y = np.concatenate(parts) if parts else np.zeros(1, dtype=np.float32)
    path = tmp_path / "synthetic.wav"
    sf.write(str(path), y, sr, subtype="PCM_16")
    return path


def test_detect_long_pauses_in_synthetic_audio(tmp_path):
    # 2s habla, 1.5s silencio (pausa larga), 2s habla, 1s silencio (no cuenta), 2s habla
    path = _write_speech_silence_wave(tmp_path, [
        (2.0, True), (1.5, False), (2.0, True), (1.0, False), (2.0, True),
    ])
    m = d.analyze(audio_path=path, transcription_text="one two three four five six " * 8)
    assert 8.0 <= m.duration_s <= 9.0
    assert m.long_pauses >= 1
    assert m.long_pause_seconds >= 1.4
    assert 0.5 < m.speech_ratio < 0.95


def test_speech_ratio_low_when_mostly_silence(tmp_path):
    path = _write_speech_silence_wave(tmp_path, [(1.0, True), (5.0, False)])
    m = d.analyze(audio_path=path, transcription_text="hello world")
    assert m.speech_ratio < 0.35
    assert any("silencio" in n.lower() or "pausas" in n.lower() for n in m.notes)


def test_wpm_calculation_with_duration_hint():
    # 60 palabras en 30 segundos → ~120 WPM.
    text = " ".join(["word"] * 60)
    m = d.analyze(audio_path=None, transcription_text=text, duration_hint=30.0)
    assert 100 <= m.words_per_minute <= 140


def test_filler_counter_handles_unigrams_and_bigrams():
    text = "Well, um , this is, like, you know, basically the best, I mean, the very best."
    m = d.analyze(audio_path=None, transcription_text=text, duration_hint=10.0)
    total = m.filler_total
    assert total >= 4
    assert any(k in m.filler_counts for k in ("um", "like", "you know", "i mean", "basically"))


def test_overall_tip_flags_fast_speech():
    text = " ".join(["word"] * 200)
    m = d.analyze(audio_path=None, transcription_text=text, duration_hint=50.0)  # 240 WPM
    assert "rápido" in m.overall_tip.lower()


def test_clipping_flag_triggered_for_saturated_audio(tmp_path):
    sr = 16000
    y = np.ones(sr * 2, dtype=np.float32)  # 2s a tope (saturado)
    path = tmp_path / "clip.wav"
    sf.write(str(path), y, sr, subtype="PCM_16")
    m = d.analyze(audio_path=path, transcription_text="hello hello hello")
    assert m.clipping_ratio > 0.5
    assert any("saturación" in n.lower() for n in m.notes)
