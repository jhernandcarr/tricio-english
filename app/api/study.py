"""Audios (listening / pronunciación) y PDF a partir de una sesión."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ..schemas import TrainerSession
from ..services import pdf as pdf_svc
from ..services import tts as tts_svc

router = APIRouter(prefix="/study", tags=["study"])


class AudioBody(BaseModel):
    text: str
    followup_questions_en: list[str] = []


@router.post("/audio/listening")
def audio_listening(body: AudioBody):
    if not body.text.strip():
        raise HTTPException(status_code=400, detail="Texto vacío")
    try:
        path = tts_svc.synthesize(body.text, kind="listening", followups=body.followup_questions_en)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TTS error: {e}")
    return FileResponse(str(path), media_type="audio/mpeg", filename=path.name)


@router.post("/audio/pronunciation")
def audio_pronunciation(body: AudioBody):
    if not body.text.strip():
        raise HTTPException(status_code=400, detail="Texto vacío")
    try:
        path = tts_svc.synthesize(body.text, kind="pronunciation", followups=body.followup_questions_en)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"TTS error: {e}")
    return FileResponse(str(path), media_type="audio/mpeg", filename=path.name)


@router.post("/pdf")
def study_pdf(session: TrainerSession):
    try:
        path = pdf_svc.build_session_pdf(session)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF error: {e}")
    return FileResponse(str(path), media_type="application/pdf", filename=path.name)
