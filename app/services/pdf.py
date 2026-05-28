"""PDF de estudio A4 con ReportLab. Imprimible, en inglés, con un recordatorio
en el pie de página: la idea es PRACTICAR, no memorizar una respuesta fija.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from ..config import GENERATED_DIR
from ..schemas import TrainerSession

FOOTER_REMINDER = (
    "Reminder: don't memorise this answer. Use the ideas, vocabulary and "
    "structures to build YOUR OWN response. The point is to improve your "
    "speaking, not to recite a script."
)


def _styles():
    base = getSampleStyleSheet()
    title = ParagraphStyle("title", parent=base["Title"], fontSize=18, spaceAfter=8)
    h2 = ParagraphStyle("h2", parent=base["Heading2"], fontSize=12,
                        textColor=colors.HexColor("#1f3a5f"), spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("body", parent=base["BodyText"], fontSize=10.5, leading=14)
    muted = ParagraphStyle("muted", parent=base["BodyText"], fontSize=9,
                           textColor=colors.HexColor("#555"), leading=12)
    return title, h2, body, muted


def _hash_id(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:12]


def build_session_pdf(session: TrainerSession) -> Path:
    """Genera una ficha A4 imprimible y devuelve la ruta del PDF."""
    title_st, h2_st, body_st, muted_st = _styles()

    out = GENERATED_DIR / f"study_{session.exam_format}_{_hash_id(session.topic + session.question_en)}.pdf"

    doc = SimpleDocTemplate(
        str(out),
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=1.6 * cm,
        bottomMargin=1.6 * cm,
        title="C1 Speaking Trainer — Study Sheet",
        author="C1 Speaking Trainer",
    )

    def on_page(canvas, _doc):
        canvas.saveState()
        canvas.setFont("Helvetica-Oblique", 8)
        canvas.setFillColor(colors.HexColor("#666"))
        canvas.drawString(2 * cm, 1 * cm, FOOTER_REMINDER[:120])
        canvas.drawRightString(A4[0] - 2 * cm, 1 * cm, f"Page {_doc.page}")
        canvas.restoreState()

    label_format = {
        "monologue": "Monologue (long turn)",
        "dialogue": "1-to-1 dialogue",
        "mediation": "Mediation",
    }.get(session.exam_format, session.exam_format)

    flow = []
    flow.append(Paragraph(f"C1 Speaking — {label_format}", title_st))
    flow.append(Paragraph(f"<b>Topic:</b> {session.topic}", body_st))
    flow.append(Spacer(1, 4))
    flow.append(HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#bbb")))

    flow.append(Paragraph("Exam task", h2_st))
    flow.append(Paragraph(session.question_en, body_st))

    if session.mediation_source:
        flow.append(Paragraph("Source text (mediation)", h2_st))
        flow.append(Paragraph(session.mediation_source, body_st))

    if session.ideas_en:
        flow.append(Paragraph("Ideas to develop", h2_st))
        flow.append(ListFlowable(
            [ListItem(Paragraph(i, body_st), leftIndent=10) for i in session.ideas_en],
            bulletType="bullet", start="•",
        ))

    if session.key_vocab:
        flow.append(Paragraph("Key vocabulary", h2_st))
        flow.append(ListFlowable(
            [ListItem(Paragraph(
                f"<b>{v.term}</b> — {v.meaning_en}<br/><i>{v.example_en}</i>",
                body_st), leftIndent=10) for v in session.key_vocab],
            bulletType="bullet", start="•",
        ))

    if session.connectors_en:
        flow.append(Paragraph("Useful connectors", h2_st))
        flow.append(Paragraph(" · ".join(session.connectors_en), body_st))

    if session.advanced_structures_en:
        flow.append(Paragraph("Advanced structures", h2_st))
        flow.append(ListFlowable(
            [ListItem(Paragraph(s, body_st), leftIndent=10) for s in session.advanced_structures_en],
            bulletType="bullet", start="•",
        ))

    if session.semantic_fields:
        flow.append(Paragraph("Semantic fields (vary your phrasing)", h2_st))
        for f in session.semantic_fields:
            flow.append(Paragraph(
                f"<b>{f.headword}</b>: {', '.join(f.synonyms)}.<br/>"
                f"<i>Nuance:</i> {f.nuance_en}<br/><i>Example:</i> {f.example_en}",
                body_st,
            ))

    if session.model_answer_en:
        flow.append(Paragraph("Model answer", h2_st))
        flow.append(Paragraph(session.model_answer_en, body_st))

    if session.dialogue_turns:
        flow.append(Paragraph("Dialogue example", h2_st))
        for t in session.dialogue_turns:
            who = (t.get("speaker") or "").capitalize()
            flow.append(Paragraph(f"<b>{who}:</b> {t.get('text', '')}", body_st))

    if session.followup_questions_en:
        flow.append(Paragraph("Follow-up questions", h2_st))
        flow.append(ListFlowable(
            [ListItem(Paragraph(q, body_st), leftIndent=10) for q in session.followup_questions_en],
            bulletType="1",
        ))

    flow.append(Spacer(1, 8))
    flow.append(HRFlowable(width="100%", thickness=0.4, color=colors.HexColor("#ccc")))
    flow.append(Paragraph("How to practise at home", h2_st))
    flow.append(ListFlowable([
        ListItem(Paragraph("Read the model answer once. Then put it away.", body_st), leftIndent=10),
        ListItem(Paragraph("Record yourself answering for 3-4 minutes with NO notes.", body_st), leftIndent=10),
        ListItem(Paragraph("Listen back: where did you stall? Mark muletillas.", body_st), leftIndent=10),
        ListItem(Paragraph("Pick 3 vocab items / 1 structure and force them into a second take.", body_st), leftIndent=10),
        ListItem(Paragraph("Answer the follow-up questions out loud, without rehearsing.", body_st), leftIndent=10),
    ], bulletType="1"))

    flow.append(Spacer(1, 6))
    flow.append(Paragraph(FOOTER_REMINDER, muted_st))

    doc.build(flow, onFirstPage=on_page, onLaterPages=on_page)
    return out
