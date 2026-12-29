from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.database import db
from app.models.schemas import (
    EmergencyActivateRequest,
    EmergencyDeactivateRequest,
    EmergencyReportRequest,
)
from app.security import get_optional_user
from app.services.emergency_service import (
    OFFICIAL_RESOURCES,
    activate_emergency,
    build_suspicious_transaction_report,
    deactivate_emergency,
    get_active_emergency,
)

router = APIRouter(prefix="/api/emergency", tags=["Emergency Financial Protection Mode"])


def _identities(user: dict | None, user_id: str | None, upi_id: str | None) -> tuple[str | None, str | None]:
    uid = user_id or (user.get("user_id") if user else None)
    upi = upi_id or (user.get("upi_id") if user else None)
    return uid, upi


@router.get("/resources")
def official_resources():
    return OFFICIAL_RESOURCES


@router.get("/status")
def emergency_status(
    user_id: str | None = None,
    upi_id: str | None = None,
    user: dict | None = Depends(get_optional_user),
):
    uid, upi = _identities(user, user_id, upi_id)
    active = get_active_emergency(user_id=uid, upi_id=upi)
    return {
        "active": bool(active),
        "session": active,
        "paused_outgoing_payments": bool(active),
        "instructions": active.get("instructions") if active else OFFICIAL_RESOURCES["immediate_instructions"],
        "bank_steps": OFFICIAL_RESOURCES["bank_steps"],
        "official_resources": OFFICIAL_RESOURCES,
    }


@router.get("/sessions")
def list_sessions(limit: int = 30):
    items = db.find_many("emergency_sessions", sort_by="activated_at", limit=limit)
    return {"sessions": items, "count": len(items)}


@router.post("/activate")
async def activate_protection(
    req: EmergencyActivateRequest,
    user: dict | None = Depends(get_optional_user),
):
    uid, upi = _identities(user, req.user_id, req.upi_id)
    if req.scope == "user" and not (uid or upi):
        raise HTTPException(
            status_code=400,
            detail="Authenticate or provide user_id / upi_id to activate user-scoped Emergency Protection Mode.",
        )
    session = activate_emergency(
        user_id=uid,
        upi_id=upi,
        scope=req.scope,
        reason=req.reason,
        duration_minutes=req.duration_minutes,
        conversation_analysis_id=req.conversation_analysis_id,
        voice_analysis_id=req.voice_analysis_id,
        target_upi=req.target_upi,
        note=req.note,
    )
    return {
        "active": True,
        "session": session,
        "report": session.get("report"),
        "paused_outgoing_payments": True,
        "instructions": session["instructions"],
        "bank_steps": session["bank_steps"],
        "official_resources": OFFICIAL_RESOURCES,
        "message": (
            "Emergency Protection Mode activated. Simulated outgoing payments are paused and "
            "a suspicious transaction report has been generated."
        ),
    }


@router.post("/deactivate")
def deactivate_protection(
    req: EmergencyDeactivateRequest | None = None,
    user: dict | None = Depends(get_optional_user),
):
    req = req or EmergencyDeactivateRequest()
    uid, upi = _identities(user, req.user_id, req.upi_id)
    session_id = req.session_id
    if not (session_id or uid or upi):
        global_active = get_active_emergency(scope="global")
        session_id = global_active["session_id"] if global_active else None
    return deactivate_emergency(session_id=session_id, user_id=uid, upi_id=upi)


@router.post("/report")
def generate_report(
    req: EmergencyReportRequest | None = None,
    user: dict | None = Depends(get_optional_user),
):
    req = req or EmergencyReportRequest()
    uid, upi = _identities(user, req.user_id, req.upi_id)
    active = get_active_emergency(user_id=uid, upi_id=upi)
    session_id = req.session_id or (active["session_id"] if active else None)
    report = build_suspicious_transaction_report(
        user_id=uid,
        upi_id=upi,
        target_upi=req.target_upi,
        conversation_analysis_id=req.conversation_analysis_id,
        voice_analysis_id=req.voice_analysis_id,
        reason=req.reason,
        note=req.note,
        session_id=session_id,
        create_alert=True,
    )
    return {"report": report, "message": "Suspicious transaction report and complaint draft generated."}
