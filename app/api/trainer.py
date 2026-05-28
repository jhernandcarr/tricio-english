"""Endpoint de generación de sesiones de Trainer."""
from __future__ import annotations

from fastapi import APIRouter

from ..schemas import TrainerRequest, TrainerSession
from ..services import trainer as trainer_svc

router = APIRouter(prefix="/trainer", tags=["trainer"])


@router.post("/generate", response_model=TrainerSession)
def generate(req: TrainerRequest) -> TrainerSession:
    return trainer_svc.generate_session(
        exam_format=req.exam_format,
        topic=req.topic,
        mediation_source=req.mediation_source,
    )
