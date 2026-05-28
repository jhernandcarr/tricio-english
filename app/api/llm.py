"""Endpoints del estado y selección de backend LLM."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel

from ..llm.client import llm_client
from ..llm.recommend import recommend_model

router = APIRouter(prefix="/llm", tags=["llm"])


class LLMSelectRequest(BaseModel):
    backend: Optional[str] = None
    base_url: Optional[str] = None
    model: Optional[str] = None


@router.get("/status")
def status() -> dict:
    st = llm_client.detect(force=False)
    rec = recommend_model()
    return {
        "available": st.available,
        "backend": st.backend,
        "base_url": st.base_url,
        "model": st.model,
        "models": st.models,
        "detail": st.detail,
        "ram": rec.to_dict(),
    }


@router.post("/select")
def select(req: LLMSelectRequest) -> dict:
    st = llm_client.select(req.backend, req.base_url, req.model)
    return {
        "available": st.available,
        "backend": st.backend,
        "base_url": st.base_url,
        "model": st.model,
        "models": st.models,
        "detail": st.detail,
    }


@router.post("/redetect")
def redetect() -> dict:
    st = llm_client.detect(force=True)
    return {
        "available": st.available,
        "backend": st.backend,
        "base_url": st.base_url,
        "model": st.model,
        "models": st.models,
        "detail": st.detail,
    }
