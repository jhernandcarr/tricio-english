"""Endpoint de búsqueda semántica de vocabulario."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from ..db import get_session
from ..services import vocab as vocab_svc

router = APIRouter(prefix="/vocab", tags=["vocab"])


@router.get("/search")
def search(
    q: str = Query(..., min_length=1, description="Texto a buscar (concepto o frase)"),
    k: int = Query(10, ge=1, le=50),
    session: Session = Depends(get_session),
) -> dict:
    results = vocab_svc.search(session, q, k=k)
    return {"query": q, "results": results}
