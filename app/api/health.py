"""Endpoint de salud para comprobar que la app responde."""
from __future__ import annotations

from fastapi import APIRouter

from .. import __version__

router = APIRouter()


@router.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok", "version": __version__}
