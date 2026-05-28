"""Tests del wrapper LLM: filtrado de tokens no latinos, extracción de JSON
y fallback mock (sin backend) en el generador del trainer.
"""
from __future__ import annotations

from app.llm.client import _extract_json, filter_non_latin, llm_client
from app.services import trainer as trainer_svc


def test_filter_non_latin_preserves_spanish_accents_and_n():
    text = "Año nuevo, ¡albricias! piña 漢字 кириллица 🚀 café"
    out = filter_non_latin(text)
    # Mantiene acentos y ñ/Ñ y ¡ ¿
    assert "ñ" in out
    assert "á" in out or "é" in out
    assert "¡" in out
    assert "café" in out
    # Elimina CJK, cirílico y emoji
    assert "漢" not in out and "字" not in out
    assert "кириллица" not in out
    assert "🚀" not in out


def test_filter_non_latin_keeps_english_punctuation():
    s = "Well — said she, “quite the thing!”"
    out = filter_non_latin(s)
    assert "Well" in out and "said" in out
    # comillas tipográficas conservadas
    assert "“" in out and "”" in out


def test_extract_json_handles_fenced_block_and_extra_text():
    raw = """Here is the JSON:
```json
{"a": 1, "b": [1, 2, 3], "c": "hi"}
```
That's all."""
    obj = _extract_json(raw)
    assert obj == {"a": 1, "b": [1, 2, 3], "c": "hi"}


def test_extract_json_returns_none_for_garbage():
    assert _extract_json("no json here") is None


def test_llm_client_demo_mode_default(monkeypatch):
    # Sin backend disponible, detect() debe devolver modo demo.
    # Forzamos la detección a fallar haciendo que httpx.get reviente.
    import httpx

    def boom(*_a, **_k):
        raise RuntimeError("no network")

    monkeypatch.setattr(httpx, "get", boom)
    # Reset el estado cacheado del cliente.
    llm_client._state = None
    llm_client._forced = None
    st = llm_client.detect(force=True)
    assert st.available is False
    assert st.backend == "demo"


def test_trainer_falls_back_to_demo_when_no_llm(monkeypatch):
    # Aseguramos modo demo.
    import httpx
    monkeypatch.setattr(httpx, "get", lambda *a, **k: (_ for _ in ()).throw(RuntimeError()))
    llm_client._state = None
    llm_client._forced = None
    s = trainer_svc.generate_session("monologue", topic="The role of social media in shaping public opinion")
    assert s.source == "demo"
    assert s.exam_format == "monologue"
    assert s.question_en
    assert len(s.ideas_en) >= 3
    assert len(s.key_vocab) >= 3
    assert s.model_answer_en
    # Determinismo por tema: dos llamadas con el mismo tema → mismo vocabulario.
    s2 = trainer_svc.generate_session("monologue", topic="The role of social media in shaping public opinion")
    assert [v.term for v in s.key_vocab] == [v.term for v in s2.key_vocab]
