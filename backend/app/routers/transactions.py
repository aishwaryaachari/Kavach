from __future__ import annotations

import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.config import settings
from app.database import db
from app.intelligence.risk_engine import compute_entity_risk_assessment
from app.models.schemas import PrecheckRequest, ReportSuspiciousRequest, SendTransactionRequest
from app.security import get_current_user, record_audit_log
from app.services.emergency_service import (
    OFFICIAL_RESOURCES,
    check_payment_allowed,
    get_active_emergency,
)
from app.services.ledger_service import execute_atomic_transfer
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/transactions", tags=["Transactions & Pre-Payment Interception"])


@router.get("")
def list_transactions(limit: int = 100, upi_id: str | None = None):
    if upi_id:
        items = db.find_many(
            "transactions",
            {"$or": [{"sender_upi": upi_id}, {"receiver_upi": upi_id}]},
            sort_by="timestamp",
            limit=limit,
        )
    else:
        items = db.find_many("transactions", sort_by="timestamp", limit=limit)
    return {"transactions": items, "count": len(items)}


@router.post("/precheck")
async def precheck_payment(req: PrecheckRequest):
    """
    Pre-Payment Fraud Interception endpoint.
    Evaluates the recipient using the full hybrid risk engine BEFORE any funds move.
    """
    wallet = db.find_one("wallets", {"upi_id": req.receiver_upi})
    if not wallet:
        raise HTTPException(status_code=404, detail=f"Recipient '{req.receiver_upi}' not found in simulation")

    # Hard block check: if an investigator/admin blocked this account, reject immediately with plain-language Cyber Cell guidance
    if wallet.get("status") == "blocked":
        reason = wallet.get("blocked_reason") or "Suspicious activity reported on this account."
        return {
            "receiver_upi": req.receiver_upi,
            "receiver_name": wallet.get("owner_name"),
            "amount": req.amount,
            "warning_title": "Payment Blocked for Your Safety",
            "user_message": (
                "This account has been blocked because it may be linked with fraudulent activity. "
                "Please do not send money and contact Cyber Cell (Helpline 1930 or cybercrime.gov.in)."
            ),
            "risk_score": 100,
            "risk_category": "Critical Risk",
            "confidence": 0.99,
            "recommended_action": "reject",
            "can_proceed_with_confirmation": False,
            "blocked_by_policy": True,
            "evidence": [
                reason,
                "Do not pay money to this UPI ID.",
                "Contact Cyber Cell: dial 1930 or visit cybercrime.gov.in.",
            ],
            "contributing_factors": [],
            "explanation": "Account is currently blocked by KAVACH safety controls.",
            "disclaimer": "Applies only inside the KAVACH simulation environment.",
        }

    assessment = compute_entity_risk_assessment(req.receiver_upi, amount=req.amount, persist=True)
    score = assessment["risk_score"]
    action = assessment["recommended_action"]

    emergency = get_active_emergency(upi_id=req.sender_upi)
    emergency_info = None
    if emergency:
        emergency_info = {
            "active": True,
            "scope": emergency.get("scope"),
            "session_id": emergency.get("session_id"),
            "expires_at": emergency.get("expires_at"),
            "message": "Emergency Protection Mode is active: simulated outgoing payments are paused.",
            "official_resources": OFFICIAL_RESOURCES,
        }
        if emergency.get("scope") == "global":
            action = "reject"
            score = 100
            emergency_info["message"] = (
                "Global Emergency Protection Mode is active. All simulated outgoing payments "
                "are paused until an administrator deactivates protection."
            )

    warning_title = None
    user_message = None
    if score >= settings.warn_threshold:
        warning_title = "Pause Before You Pay"
        user_message = (
            "This account may be linked with fraudulent activity. "
            "Please verify carefully, do not send money if unsure, and contact Cyber Cell (1930) if you suspect a scam."
        )
        existing_alert = db.find_one("fraud_alerts", {"entity_id": req.receiver_upi, "status": "open"})
        if not existing_alert:
            alert_doc = {
                "alert_id": f"ALT-{secrets.token_hex(4).upper()}",
                "entity_id": req.receiver_upi,
                "title": f"Suspicious recipient intercepted: {req.receiver_upi}",
                "risk_score": score,
                "risk_category": assessment["risk_category"],
                "severity": "critical" if score >= 80 else "high",
                "status": "open",
                "source": "precheck_interception",
                "evidence": assessment["evidence"][:4],
                "recommended_action": action,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            db.insert_one("fraud_alerts", alert_doc)
            await ws_manager.broadcast("fraud_alert", alert_doc)

    return {
        "receiver_upi": req.receiver_upi,
        "receiver_name": wallet.get("owner_name"),
        "amount": req.amount,
        "warning_title": warning_title,
        "user_message": user_message,
        "risk_score": score,
        "risk_category": assessment["risk_category"],
        "confidence": assessment["confidence"],
        "recommended_action": action,
        "can_proceed_with_confirmation": action in {"allow", "warn", "hold"} and not (
            emergency_info and emergency_info["scope"] == "global"
        ),
        "blocked_by_policy": action == "reject",
        "emergency_protection": emergency_info,
        "evidence": assessment["evidence"],
        "contributing_factors": assessment["contributing_factors"],
        "explanation": assessment["explanation"],
        "policy_thresholds": {
            "warn": settings.warn_threshold,
            "hold": settings.hold_threshold,
            "reject": settings.reject_threshold,
        },
        "disclaimer": (
            "This pre-payment check applies only within the KAVACH simulation. "
            "It cannot block real-world UPI payments."
        ),
    }


@router.post("/send")
async def send_payment(req: SendTransactionRequest, user: dict = Depends(get_current_user)):
    sender_upi = req.sender_upi or user.get("upi_id")
    if not sender_upi:
        raise HTTPException(status_code=400, detail="Sender UPI ID is required")

    # Emergency Protection Mode: hard pause on all simulated outgoing payments
    protection = check_payment_allowed(user_id=user["user_id"], upi_id=sender_upi)
    if not protection["allowed"]:
        record_audit_log(
            user["user_id"],
            user["role"],
            "emergency_payment_blocked",
            "emergency_session",
            protection["session_id"],
            {"receiver_upi": req.receiver_upi, "amount": req.amount},
        )
        raise HTTPException(status_code=423, detail=protection)

    # Enforce manual block before anything else
    recv_wallet = db.find_one("wallets", {"upi_id": req.receiver_upi})
    if recv_wallet and recv_wallet.get("status") == "blocked":
        raise HTTPException(
            status_code=403,
            detail=(
                "Payment blocked: This account may be linked with fraudulent activity. "
                "Please do not send money and contact Cyber Cell (1930)."
            ),
        )

    # Always run pre-payment risk assessment
    assessment = compute_entity_risk_assessment(req.receiver_upi, amount=req.amount, persist=True)
    score = assessment["risk_score"]
    action = assessment["recommended_action"]

    if action == "reject":
        txn_doc, dup = execute_atomic_transfer(
            sender_upi,
            req.receiver_upi,
            req.amount,
            req.idempotency_key,
            txn_status="blocked_by_policy",
            category=req.category,
            note=req.note,
            risk_score=score,
            risk_category=assessment["risk_category"],
            detection_reasons=assessment["evidence"][:4],
            policy_action=action,
            actor_id=user["user_id"],
            actor_role=user["role"],
        )
        await ws_manager.broadcast("transaction", txn_doc)
        return {
            "transaction": txn_doc,
            "duplicate": dup,
            "assessment": assessment,
            "message": "Simulated transaction blocked by KAVACH critical-risk policy.",
        }

    if action in {"warn", "hold"} and not req.confirm_high_risk:
        return {
            "requires_confirmation": True,
            "policy_action": action,
            "assessment": assessment,
            "message": "Pre-payment warning triggered. Confirm to proceed or cancel the simulated transfer.",
        }

    merchant = db.find_one("merchants", {"upi_id": req.receiver_upi})
    txn_doc, dup = execute_atomic_transfer(
        sender_upi,
        req.receiver_upi,
        req.amount,
        req.idempotency_key,
        txn_status="completed",
        category=req.category,
        note=req.note,
        merchant_id=merchant["merchant_id"] if merchant else None,
        risk_score=score,
        risk_category=assessment["risk_category"],
        detection_reasons=assessment["evidence"][:4],
        policy_action=action,
        actor_id=user["user_id"],
        actor_role=user["role"],
    )
    await ws_manager.broadcast("transaction", txn_doc)
    return {
        "transaction": txn_doc,
        "duplicate": dup,
        "assessment": assessment,
        "requires_confirmation": False,
    }


@router.post("/report")
async def report_suspicious(req: ReportSuspiciousRequest, user: dict = Depends(get_current_user)):
    alert_id = f"ALT-{secrets.token_hex(4).upper()}"
    alert_doc = {
        "alert_id": alert_id,
        "entity_id": req.target_upi,
        "title": f"User report filed against {req.target_upi}",
        "risk_score": 65,
        "risk_category": "High Risk",
        "severity": "high",
        "status": "open",
        "source": "user_report",
        "reported_by": user["user_id"],
        "evidence": [req.reason] + [f"Txn ref: {t}" for t in req.evidence_txn_ids],
        "recommended_action": "warn",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    db.insert_one("fraud_alerts", alert_doc)
    record_audit_log(user["user_id"], user["role"], "user_report_submitted", "fraud_alert", alert_id, {"target_upi": req.target_upi})
    await ws_manager.broadcast("fraud_alert", alert_doc)
    return {"alert": alert_doc, "message": "Suspicious recipient report logged for investigator review."}
