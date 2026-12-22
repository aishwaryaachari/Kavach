from __future__ import annotations

import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app.config import settings
from app.database import db
from app.models.schemas import (
    FeedbackSubmitRequest,
    InvestigationCreateRequest,
    InvestigationUpdateRequest,
    PolicyUpdateRequest,
)
from app.security import record_audit_log

router = APIRouter(prefix="/api/investigations", tags=["Investigations & Feedback"])


@router.get("")
def list_investigations(limit: int = 100):
    return {"investigations": db.find_many("ai_investigations", sort_by="created_at", limit=limit)}


@router.post("")
def create_investigation(req: InvestigationCreateRequest):
    inv_id = f"INV-{secrets.token_hex(4).upper()}"
    doc = {
        "investigation_id": inv_id,
        "title": req.title,
        "entity_id": req.entity_id,
        "trigger": "investigator_manual",
        "orchestrator": "manual",
        "status": "open",
        "priority": req.priority,
        "risk_score": 0,
        "risk_category": "Medium Risk",
        "report_markdown": req.summary,
        "agent_findings": [],
        "notes": [],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    db.insert_one("ai_investigations", doc)
    record_audit_log("investigator", "investigator", "investigation_created", "investigation", inv_id)
    return doc


@router.patch("/{investigation_id}")
def update_investigation(investigation_id: str, req: InvestigationUpdateRequest):
    inv = db.find_one("ai_investigations", {"investigation_id": investigation_id})
    if not inv:
        raise HTTPException(status_code=404, detail="Investigation not found")

    updates: dict = {}
    if req.status:
        updates["status"] = req.status
    if req.priority:
        updates["priority"] = req.priority
    if updates:
        db.update_one("ai_investigations", {"investigation_id": investigation_id}, {"$set": updates})
    if req.note:
        note_entry = {
            "note": req.note,
            "author": "investigator",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        db.update_one("ai_investigations", {"investigation_id": investigation_id}, {"$push": {"notes": note_entry}})

    record_audit_log("investigator", "investigator", "investigation_updated", "investigation", investigation_id, updates)
    return db.find_one("ai_investigations", {"investigation_id": investigation_id})


@router.post("/feedback")
def submit_feedback(req: FeedbackSubmitRequest):
    alert = db.find_one("fraud_alerts", {"alert_id": req.alert_id})
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    fb_id = f"FBK-{secrets.token_hex(4).upper()}"
    doc = {
        "feedback_id": fb_id,
        "alert_id": req.alert_id,
        "entity_id": alert.get("entity_id"),
        "label": req.label,
        "evidence_notes": req.evidence_notes,
        "model_version": "kavach-hybrid-v1.0",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    db.insert_one("investigation_feedback", doc)

    new_status = "closed" if req.label in {"false_positive", "confirmed_suspicious"} else "in_review"
    db.update_one(
        "fraud_alerts",
        {"alert_id": req.alert_id},
        {"$set": {"status": new_status, "investigator_label": req.label}},
    )
    record_audit_log("investigator", "investigator", "feedback_submitted", "fraud_alert", req.alert_id, {"label": req.label})
    return doc


@router.get("/model-metrics")
def model_metrics():
    feedback = db.find_many("investigation_feedback", limit=500)
    counts = {
        "confirmed_suspicious": 0,
        "suspected": 0,
        "false_positive": 0,
        "needs_investigation": 0,
    }
    for f in feedback:
        lbl = f.get("label")
        if lbl in counts:
            counts[lbl] += 1
    total_reviewed = counts["confirmed_suspicious"] + counts["false_positive"]
    precision = round(counts["confirmed_suspicious"] / total_reviewed, 3) if total_reviewed else None
    return {
        "model_version": "kavach-hybrid-v1.0",
        "feedback_counts": counts,
        "total_feedback": len(feedback),
        "reviewed_precision": precision,
        "policy_thresholds": {
            "warn": settings.warn_threshold,
            "hold": settings.hold_threshold,
            "reject": settings.reject_threshold,
        },
        "note": "Feedback is stored with evidence references for controlled evaluation; unverified reports are never auto-labeled as confirmed fraud.",
    }


@router.put("/policy")
def update_policy(req: PolicyUpdateRequest):
    if not (req.warn_threshold < req.hold_threshold < req.reject_threshold):
        raise HTTPException(status_code=400, detail="Thresholds must satisfy warn < hold < reject")
    settings.warn_threshold = req.warn_threshold
    settings.hold_threshold = req.hold_threshold
    settings.reject_threshold = req.reject_threshold
    record_audit_log("admin", "admin", "policy_updated", "risk_policy", "default", req.model_dump())
    return {"policy_thresholds": req.model_dump()}


@router.get("/audit-logs")
def audit_logs(limit: int = 100):
    return {"logs": db.find_many("audit_logs", sort_by="timestamp", limit=limit)}


@router.get("/blocked")
def list_blocked_accounts():
    wallets = db.find_many("wallets", {"status": "blocked"}, limit=200)
    return {"blocked": wallets}


@router.post("/block")
async def block_account(payload: dict):
    from app.services.ws_manager import ws_manager

    upi_id = str(payload.get("upi_id", "")).strip()
    reason = str(payload.get("reason", "Flagged for suspicious spam/fraudulent inflows")).strip()
    if not upi_id:
        raise HTTPException(status_code=400, detail="upi_id is required")

    wallet = db.find_one("wallets", {"upi_id": upi_id})
    now = datetime.now(timezone.utc).isoformat()
    if not wallet:
        raise HTTPException(status_code=404, detail=f"Wallet '{upi_id}' not found")

    db.update_one(
        "wallets",
        {"upi_id": upi_id},
        {"$set": {"status": "blocked", "blocked_reason": reason, "blocked_at": now}},
    )
    alert_id = f"ALT-{secrets.token_hex(4).upper()}"
    alert_doc = {
        "alert_id": alert_id,
        "entity_id": upi_id,
        "title": f"Account blocked: {upi_id}",
        "risk_score": 98,
        "risk_category": "Critical Risk",
        "severity": "critical",
        "status": "open",
        "source": "manual_block",
        "evidence": [reason, "Blocked from receiving simulated UPI payments."],
        "recommended_action": "reject",
        "created_at": now,
    }
    db.insert_one("fraud_alerts", alert_doc)
    record_audit_log("admin", "admin", "account_blocked", "wallet", upi_id, {"reason": reason})
    await ws_manager.broadcast("fraud_alert", alert_doc)
    await ws_manager.broadcast("account_blocked", {"upi_id": upi_id, "reason": reason, "blocked_at": now})
    return {"upi_id": upi_id, "status": "blocked", "reason": reason, "blocked_at": now}


@router.post("/unblock")
def unblock_account(payload: dict):
    upi_id = str(payload.get("upi_id", "")).strip()
    if not upi_id:
        raise HTTPException(status_code=400, detail="upi_id is required")
    db.update_one(
        "wallets",
        {"upi_id": upi_id},
        {"$set": {"status": "active", "blocked_reason": None, "blocked_at": None}},
    )
    record_audit_log("admin", "admin", "account_unblocked", "wallet", upi_id, {})
    return {"upi_id": upi_id, "status": "active"}
