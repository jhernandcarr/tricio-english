"""Tests de extremo a extremo de los endpoints principales con TestClient.

Las dependencias pesadas (faster-whisper) no se invocan aquí: la app puede
funcionar en modo demostración (sin LLM) y aun así pasar este flujo.
"""
from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from app.llm.client import llm_client
from app.main import create_app


@pytest.fixture(scope="module")
def client(monkeypatch_session=None):
    # Forzamos modo demo: cortamos cualquier conexión saliente del cliente LLM.
    real_get = httpx.get

    def blocked(*_a, **_k):
        raise RuntimeError("blocked in tests")

    httpx.get = blocked  # type: ignore[assignment]
    llm_client._state = None
    llm_client._forced = None
    try:
        app = create_app()
        with TestClient(app) as c:
            yield c
    finally:
        httpx.get = real_get  # type: ignore[assignment]


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_openapi_docs(client):
    r = client.get("/docs")
    assert r.status_code == 200
    assert "Swagger" in r.text or "swagger" in r.text


def test_llm_status_demo(client):
    r = client.get("/llm/status")
    assert r.status_code == 200
    data = r.json()
    assert data["available"] is False
    assert "ram" in data
    assert data["ram"]["total_ram_gb"] > 0


def test_trainer_generate_monologue(client):
    r = client.post("/trainer/generate", json={"exam_format": "monologue", "topic": "Remote work"})
    assert r.status_code == 200
    s = r.json()
    assert s["source"] == "demo"
    assert s["exam_format"] == "monologue"
    assert s["model_answer_en"]
    assert len(s["key_vocab"]) >= 3


def test_trainer_generate_mediation_with_source(client):
    r = client.post("/trainer/generate", json={
        "exam_format": "mediation",
        "topic": "AI regulation",
        "mediation_source": "Last week, the EU passed a new AI act…",
    })
    assert r.status_code == 200
    s = r.json()
    assert s["mediation_source"].startswith("Last week")


def test_evaluate_text_demo(client):
    r = client.post("/feedback/evaluate-text", json={
        "exam_format": "monologue",
        "topic": "Remote work",
        "question": "Discuss remote work.",
        "answer": "Well, um, I think remote work is, like, basically a double-edged sword. "
                  "On the one hand, you save commuting time; on the other, you may take its toll on team cohesion. "
                  "By and large, we need to strike a balance.",
    })
    assert r.status_code == 200
    fb = r.json()
    assert fb["source"] == "demo"
    assert isinstance(fb["strengths_en"], list)
    assert isinstance(fb["improvements_en"], list)


def test_vocab_search(client):
    r = client.get("/vocab/search", params={"q": "balance"})
    assert r.status_code == 200
    data = r.json()
    assert data["query"] == "balance"
    # Hay al menos un resultado de la semilla.
    assert len(data["results"]) >= 1
    top = data["results"][0]
    assert "score" in top and 0.0 <= top["score"] <= 1.0
