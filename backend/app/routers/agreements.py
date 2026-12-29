from __future__ import annotations

import io
import secrets
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from app.database import db
from app.intelligence.agreement_engine import (
    AGREEMENT_DISCLAIMER,
    AGREEMENT_GUIDANCE,
    SAMPLE_AGREEMENTS,
    analyze_agreement,
    extract_agreement_text,
)
from app.models.schemas import AgreementAnalyzeTextRequest
from app.security import get_optional_user, record_audit_log
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/lending/agreement", tags=["Smart Loan Agreement Analyzer"])


@router.get("/examples")
def list_examples():
    return {
        "samples": SAMPLE_AGREEMENTS,
        "safety_guidance": AGREEMENT_GUIDANCE,
        "disclaimer": AGREEMENT_DISCLAIMER,
        "supported_formats": [".pdf", ".docx", ".txt", ".md"],
    }


@router.get("/analyses")
def list_analyses(limit: int = 30):
    items = db.find_many("agreement_analyses", sort_by="created_at", limit=limit)
    return {"analyses": items, "count": len(items)}


@router.get("/sample-file/{sample_id}")
def sample_file(sample_id: str, fmt: str = "pdf"):
    sample = next((s for s in SAMPLE_AGREEMENTS if s["id"] == sample_id), None)
    if not sample:
        raise HTTPException(status_code=404, detail="Sample agreement not found")
    stem = sample["id"]
    if fmt.lower() == "txt":
        return Response(
            content=sample["text"].encode("utf-8"),
            media_type="text/plain",
            headers={"Content-Disposition": f'attachment; filename="kavach_{stem}.txt"'},
        )
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4)
        styles = getSampleStyleSheet()
        story = [Paragraph("KAVACH Synthetic Loan Agreement Sample", styles["Title"]), Spacer(1, 12)]
        for line in sample["text"].splitlines():
            if line.strip():
                story.append(Paragraph(line.replace("&", "&amp;").replace("<", "&lt;"), styles["Normal"]))
                story.append(Spacer(1, 4))
        doc.build(story)
        return Response(
            content=buffer.getvalue(),
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="kavach_{stem}.pdf"'},
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not generate sample PDF: {exc}") from exc


async def _persist_analysis(
    text: str,
    filename: str,
    app_name: str | None,
    lender_id: str | None,
    meta: dict[str, Any] | None,
    actor: str | None,
    actor_role: str,
) -> dict[str, Any]:
    result = analyze_agreement(text, filename=filename, app_name=app_name, lender_id=lender_id, meta=meta)
    now = datetime.now(timezone.utc).isoformat()
    analysis_id = f"AGR-{secrets.token_hex(4).upper()}"
    doc = {
        "analysis_id": analysis_id,
        "analyzed_by": actor or "anonymous",
        "text_excerpt": text[:500],
        **result,
        "created_at": now,
    }
    db.insert_one("agreement_analyses", doc)
    record_audit_log(
        actor or "anonymous",
        actor_role,
        "loan_agreement_analyzed",
        "agreement_analysis",
        analysis_id,
        {
            "filename": filename,
            "risk_score": result["risk_score"],
            "hidden_charge_count": len(result["fields"]["hidden_charges"]),
            "penalty_count": len(result["fields"]["late_payment_penalties"]),
        },
    )

    if result["risk_score"] >= 60:
        alert_id = f"ALT-{secrets.token_hex(4).upper()}"
        alert_doc = {
            "alert_id": alert_id,
            "entity_id": lender_id or result["app_name"],
            "title": f"Risky loan agreement clauses detected: {result['risk_category']}",
            "risk_score": result["risk_score"],
            "risk_category": result["risk_category"],
            "severity": "critical" if result["risk_score"] >= 80 else "high",
            "status": "open",
            "source": "agreement_analysis",
            "analysis_id": analysis_id,
            "evidence": [h["phrase"] for h in result["highlights"][:5]] or [result["summary"]],
            "recommended_action": result["recommendation"],
            "created_at": now,
        }
        db.insert_one("fraud_alerts", alert_doc)
        await ws_manager.broadcast("fraud_alert", alert_doc)

    await ws_manager.broadcast("agreement_analysis", doc)
    return doc


@router.post("/analyze-text")
async def analyze_agreement_text(
    req: AgreementAnalyzeTextRequest,
    user: dict | None = Depends(get_optional_user),
):
    return await _persist_analysis(
        text=req.text,
        filename=req.filename,
        app_name=req.app_name,
        lender_id=req.lender_id,
        meta={"page_count": 1, "text_length": len(req.text)},
        actor=user.get("user_id") if user else None,
        actor_role=user.get("role", "anonymous") if user else "anonymous",
    )


@router.post("/analyze")
async def analyze_agreement_upload(
    file: UploadFile = File(...),
    app_name: str | None = Form(default=None),
    lender_id: str | None = Form(default=None),
    user: dict | None = Depends(get_optional_user),
):
    data = await file.read()
    try:
        text, _, meta = extract_agreement_text(file.filename or "agreement.txt", data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return await _persist_analysis(
        text=text,
        filename=file.filename or "agreement.txt",
        app_name=app_name,
        lender_id=lender_id,
        meta=meta,
        actor=user.get("user_id") if user else None,
        actor_role=user.get("role", "anonymous") if user else "anonymous",
    )
