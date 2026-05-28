"""Endpoints de evaluación: texto y audio (con transcripción Whisper + métricas)."""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from ..schemas import EvaluateTextRequest, ExamFormat, Feedback
from ..services import delivery as delivery_svc
from ..services import feedback as feedback_svc
from ..services import phonetics as phonetics_svc
from ..services import stt as stt_svc

router = APIRouter(prefix="/feedback", tags=["feedback"])


@router.post("/evaluate-text", response_model=Feedback)
def evaluate_text(req: EvaluateTextRequest) -> Feedback:
    return feedback_svc.evaluate(
        exam_format=req.exam_format,
        topic=req.topic,
        question=req.question,
        answer=req.answer,
        mediation_source=req.mediation_source,
    )


@router.post("/evaluate-audio")
async def evaluate_audio(
    audio: UploadFile = File(...),
    exam_format: ExamFormat = Form("monologue"),
    topic: str = Form(""),
    question: str = Form(""),
    mediation_source: Optional[str] = Form(None),
    reference_text: Optional[str] = Form(None),
):
    """Recibe audio, lo transcribe, calcula métricas y devuelve feedback."""
    suffix = Path(audio.filename or "audio.webm").suffix or ".webm"
    tmp = Path(tempfile.mkstemp(prefix="practice_", suffix=suffix)[1])
    try:
        data = await audio.read()
        if not data:
            raise HTTPException(status_code=400, detail="Audio vacío")
        tmp.write_bytes(data)

        tr = stt_svc.transcribe(tmp)
        metrics = delivery_svc.analyze(
            audio_path=tmp,
            transcription_text=tr.text,
            words=tr.words or None,
            duration_hint=tr.duration_s,
            avg_logprob=tr.avg_logprob,
        )
        fb = feedback_svc.evaluate(
            exam_format=exam_format,
            topic=topic,
            question=question,
            answer=tr.text,
            mediation_source=mediation_source,
        )
        phonetic = phonetics_svc.compare(
            candidate_text=tr.text,
            reference_text=(reference_text or ""),
        ) if reference_text else phonetics_svc.compare("", "")

        return {
            "transcription": {
                "text": tr.text,
                "language": tr.language,
                "duration_s": tr.duration_s,
                "available": tr.available,
                "note": tr.note,
                "low_confidence_words": [
                    {"word": w.word, "probability": round(w.probability, 3),
                     "start": round(w.start, 2), "end": round(w.end, 2)}
                    for w in tr.low_confidence_words[:30]
                ],
            },
            "metrics": metrics.__dict__,
            "feedback": fb.model_dump(),
            "phonetic": phonetic.__dict__,
        }
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except Exception:
            pass
