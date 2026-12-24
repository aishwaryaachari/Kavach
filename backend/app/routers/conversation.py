from __future__ import annotations

import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.database import db
from app.intelligence.conversation_engine import (
    DISCLAIMER,
    SAMPLE_MESSAGES,
    SAFETY_GUIDANCE,
    analyze_conversation,
)
from app.models.schemas import ConversationAnalyzeRequest
from app.security import get_optional_user, record_audit_log
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/conversation", tags=["AI Scam Conversation Detector"])


@router.get("/examples")
def list_examples():
    return {
        "samples": SAMPLE_MESSAGES,
        "safety_guidance": SAFETY_GUIDANCE,
        "disclaimer": DISCLAIMER,
    }


@router.get("/analyses")
def list_analyses(limit: int = 30):
    items = db.find_many("conversation_analyses", sort_by="created_at", limit=limit)
    return {"analyses": items, "count": len(items)}


@router.post("/analyze")
async def detect_scam_conversation(
    req: ConversationAnalyzeRequest,
    user: dict | None = Depends(get_optional_user),
):
    """
    AI Scam Conversation Detector.
    Detects manipulation, urgency, fake rewards, payment requests, and credential
    harvesting BEFORE a payment is made, with exact phrase-level explanations.
    """
    result = analyze_conversation(req.message, channel=req.channel, sender=req.sender)
    now = datetime.now(timezone.utc).isoformat()
    analysis_id = f"CNV-{secrets.token_hex(4).upper()}"
    actor = user.get("user_id") if user else "anonymous"

    doc = {
        "analysis_id": analysis_id,
        "channel": req.channel,
        "sender": req.sender,
        "analyzed_by": actor,
        "message_excerpt": req.message[:500],
        **result,
        "created_at": now,
    }
    db.insert_one("conversation_analyses", doc)
    record_audit_log(
        actor,
        user.get("role", "anonymous") if user else "anonymous",
        "conversation_analyzed",
        "conversation_analysis",
        analysis_id,
        {"channel": req.channel, "risk_score": result["risk_score"]},
    )

    # Raise an explainable intelligence alert for high-risk messages
    if result["risk_score"] >= 60:
        alert_id = f"ALT-{secrets.token_hex(4).upper()}"
        entity = result["suspect_upi_ids"][0] if result["suspect_upi_ids"] else "conversation_channel"
        alert_doc = {
            "alert_id": alert_id,
            "entity_id": entity,
            "title": f"Scam conversation detected ({req.channel}): {result['verdict']}",
            "risk_score": result["risk_score"],
            "risk_category": result["risk_category"],
            "severity": "critical" if result["risk_score"] >= 80 else "high",
            "status": "open",
            "source": "conversation_analysis",
            "analysis_id": analysis_id,
            "evidence": [h["phrase"] for h in result["highlights"][:5]] or [result["summary"]],
            "recommended_action": result["recommended_action"],
            "created_at": now,
        }
        db.insert_one("fraud_alerts", alert_doc)
        await ws_manager.broadcast("fraud_alert", alert_doc)

    await ws_manager.broadcast("conversation_analysis", doc)
    return doc
