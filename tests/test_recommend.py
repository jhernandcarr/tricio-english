"""Tests de la recomendación de modelo por RAM."""
from __future__ import annotations

from app.llm.recommend import recommend_model


def test_recommend_low_memory():
    r = recommend_model(ram_gb=6.0)
    assert r.tier.startswith("≤8") or "8" in r.tier
    joined = " ".join(r.models).lower()
    assert "3b" in joined or "phi" in joined
    assert "irá justo" in r.note.lower() or "justo" in r.note.lower()


def test_recommend_16gb_tier():
    r = recommend_model(ram_gb=16.0)
    assert "16" in r.tier
    joined = " ".join(r.models).lower()
    assert "7b" in joined or "8b" in joined


def test_recommend_32gb_tier():
    r = recommend_model(ram_gb=32.0)
    assert "32" in r.tier
    joined = " ".join(r.models).lower()
    assert "14b" in joined or "12b" in joined or "8b" in joined


def test_recommend_64gb_tier_includes_big_models():
    r = recommend_model(ram_gb=96.0)
    assert "64" in r.tier or "más" in r.tier.lower()
    joined = " ".join(r.models).lower()
    assert "27b" in joined or "32b" in joined


def test_recommendation_dict_serialises():
    d = recommend_model(ram_gb=16.0).to_dict()
    assert d["total_ram_gb"] == 16.0
    assert isinstance(d["models"], list)
    assert "lmstudio_hint" in d and "ollama_hint" in d
