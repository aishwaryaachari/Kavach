from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from app.database import db
from app.security import record_audit_log
from app.services.ws_manager import ws_manager

OFFICIAL_RESOURCES: dict[str, Any] = {
    "cyber_crime_helpline": "1930 (24×7, India)",
    "cyber_crime_portal": "https://cybercrime.gov.in",
    "what_to_report": (
        "National Cyber Crime Reporting Portal (cybercrime.gov.in) and the 24×7 helpline 1930 "
        "for financial fraud, UPI scams, OTP/PIN theft, and task/investment scams."
    ),
    "bank_steps": [
        "Call your bank's official fraud desk / customer care immediately (number printed on your card or bank app) and report the transaction.",
        "Ask the bank to block/freeze the beneficiary account and initiate a UPI dispute or chargeback — reporting within 24 hours improves recovery chances.",
        "Visit your nearest bank branch with a written complaint and obtain a stamped acknowledgement/receipt.",
        "Change your UPI PIN and enable transaction limits/alerts; never share OTP, PIN, CVV, or screen access.",
    ],
    "immediate_instructions": [
        "Stop all outgoing payments now — Emergency Protection Mode has paused simulated transfers.",
        "Do not delete the scam messages, call logs, QR codes, or UPI IDs; capture screenshots as evidence.",
        "Do not click links, install APKs, or give remote screen access to anyone who contacted you.",
        "Verify any 'bank official' or 'police' claim independently using official contact details.",
        "Dial 1930 or file a report at https://cybercrime.gov.in with your transaction reference IDs.",
    ],
    "evidence_checklist": [
        "Transaction ID / UPI reference number, date, time, and amount",
        "Suspect UPI ID, account number, phone number, or QR code image",
        "Screenshots of the WhatsApp / SMS / Telegram conversation and links",
        "Bank statement entry and complaint acknowledgement number",
    ],
    "disclaimer": (
        "KAVACH is a self-contained simulation. Emergency Protection Mode pauses only simulated outgoing "
        "payments and prepares a complaint draft; it cannot block real UPI payments or file real police reports. "
        "Helpline 1930 and cybercrime.gov.in are official Indian cybercrime reporting channels."
    ),
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_ts(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def get_active_emergency(
    user_id: str | None = None,
    upi_id: str | None = None,
    scope: str | None = None,
) -> dict[str, Any] | None:
    """Return the latest non-expired emergency protection session matching the caller."""
    sessions = db.find_many("emergency_sessions", {"status": "active"}, sort_by="activated_at", limit=200)
    now = _now()
    matches: list[dict[str, Any]] = []
    for s in sessions:
        expires = _parse_ts(s.get("expires_at"))
        if expires and expires <= now:
            db.update_one("emergency_sessions", {"session_id": s["session_id"]}, {"$set": {"status": "expired"}})
            continue
        if scope and s.get("scope") != scope:
            continue
        if s.get("scope") == "global":
            matches.append(s)
        elif (user_id and s.get("user_id") == user_id) or (upi_id and s.get("upi_id") == upi_id):
            matches.append(s)
    return matches[0] if matches else None


def check_payment_allowed(user_id: str | None = None, upi_id: str | None = None) -> dict[str, Any]:
    active = get_active_emergency(user_id=user_id, upi_id=upi_id)
    if not active:
        return {"allowed": True, "active_session": None}
    return {
        "allowed": False,
        "active_session": active,
        "scope": active.get("scope"),
        "session_id": active.get("session_id"),
        "expires_at": active.get("expires_at"),
        "reason": active.get("reason"),
        "message": (
            "EMERGENCY PROTECTION ACTIVE: All simulated outgoing payments are temporarily paused "
            "to protect you. Deactivate protection only after you have verified your safety."
        ),
        "official_resources": OFFICIAL_RESOURCES,
    }


def _build_complaint_text(report: dict[str, Any]) -> str:
    lines = [
        "KAVACH — SUSPICIOUS TRANSACTION / CYBER FRAUD COMPLAINT DRAFT (SIMULATION)",
        "=" * 74,
        f"Report ID: {report['report_id']}",
        f"Generated (UTC): {report['generated_at']}",
        f"Reporter UPI ID: {report.get('upi_id') or 'Not specified'}",
        f"Suspect UPI / Counterparty: {report.get('target_upi') or 'See transactions below'}",
        f"Reason: {report.get('reason') or 'Suspected financial fraud'}",
    ]
    if report.get("note"):
        lines.append(f"Additional note: {report['note']}")
    lines += [
        "",
        f"Suspicious transactions listed: {len(report['suspicious_transactions'])}",
        f"Total flagged amount: INR {report['total_suspicious_amount']:.2f}",
    ]
    for t in report["suspicious_transactions"][:10]:
        lines.append(
            f"  - {t.get('timestamp', '')} | {t.get('txn_id', '')} | "
            f"INR {t.get('amount', 0)} | {t.get('sender_upi', '')} -> {t.get('receiver_upi', '')} | "
            f"risk {t.get('risk_score', 0)} | {t.get('status', '')}"
        )
        if t.get("detection_reasons"):
            lines.append(f"      Reasons: {'; '.join(t['detection_reasons'])}")
    if report.get("conversation_evidence"):
        ce = report["conversation_evidence"]
        lines += [
            "",
            f"Linked conversation analysis: {ce.get('analysis_id')} "
            f"(risk {ce.get('risk_score')}/100 — {ce.get('verdict')})",
            f"Flagged phrases: {', '.join(ce.get('flagged_phrases', [])[:10])}",
        ]
    if report.get("voice_evidence"):
        ve = report["voice_evidence"]
        lines += [
            "",
            f"Linked voice-call analysis: {ve.get('analysis_id')} "
            f"(risk {ve.get('risk_score')}/100 — {ve.get('verdict')})",
            f"Claimed identities: {', '.join(ve.get('impersonation_claims', [])[:6]) or 'None detected'}",
            f"Flagged statements: {', '.join(ve.get('flagged_phrases', [])[:10])}",
        ]
    lines += [
        "",
        "IMMEDIATE ACTIONS (OFFICIAL INDIA GUIDANCE)",
        "-" * 74,
    ]
    for i, step in enumerate(OFFICIAL_RESOURCES["immediate_instructions"], 1):
        lines.append(f"{i}. {step}")
    lines += ["", "CONTACT YOUR BANK", "-" * 74]
    for i, step in enumerate(OFFICIAL_RESOURCES["bank_steps"], 1):
        lines.append(f"{i}. {step}")
    lines += [
        "",
        "OFFICIAL CYBERCRIME REPORTING",
        "-" * 74,
        f"Helpline: {OFFICIAL_RESOURCES['cyber_crime_helpline']}",
        f"Portal: {OFFICIAL_RESOURCES['cyber_crime_portal']}",
        "Evidence checklist: " + "; ".join(OFFICIAL_RESOURCES["evidence_checklist"]),
        "",
        OFFICIAL_RESOURCES["disclaimer"],
    ]
    return "\n".join(lines)


def build_suspicious_transaction_report(
    *,
    user_id: str | None = None,
    upi_id: str | None = None,
    target_upi: str | None = None,
    conversation_analysis_id: str | None = None,
    voice_analysis_id: str | None = None,
    reason: str | None = None,
    note: str | None = None,
    session_id: str | None = None,
    create_alert: bool = False,
) -> dict[str, Any]:
    """Compile recent transactions, flagged evidence, and an official-style complaint draft."""
    now = _now().isoformat()
    resolved_upi = upi_id
    if not resolved_upi and user_id:
        w = db.find_one("wallets", {"owner_id": user_id})
        resolved_upi = w.get("upi_id") if w else None

    if resolved_upi:
        txns = db.find_many(
            "transactions",
            {"$or": [{"sender_upi": resolved_upi}, {"receiver_upi": resolved_upi}]},
            sort_by="timestamp",
            limit=50,
        )
    else:
        txns = db.find_many("transactions", sort_by="timestamp", limit=50)

    suspicious = [
        t for t in txns
        if (t.get("risk_score") or 0) >= 45
        or t.get("status") == "blocked_by_policy"
        or (target_upi and (t.get("receiver_upi") == target_upi or t.get("sender_upi") == target_upi))
    ]
    suspicious = suspicious[:25]
    flagged = [
        {
            "txn_id": t.get("txn_id"),
            "timestamp": t.get("timestamp"),
            "sender_upi": t.get("sender_upi"),
            "receiver_upi": t.get("receiver_upi"),
            "amount": t.get("amount"),
            "status": t.get("status"),
            "risk_score": t.get("risk_score", 0),
            "risk_category": t.get("risk_category"),
            "detection_reasons": t.get("detection_reasons", []),
        }
        for t in suspicious
    ]
    total_amount = round(sum(float(t.get("amount") or 0) for t in flagged), 2)

    linked_alerts = db.find_many("fraud_alerts", sort_by="created_at", limit=30)
    entity_keys = {k for k in [resolved_upi, target_upi] if k}
    linked_alerts = [
        {"alert_id": a.get("alert_id"), "title": a.get("title"), "risk_score": a.get("risk_score"), "source": a.get("source")}
        for a in linked_alerts
        if a.get("entity_id") in entity_keys or a.get("source") in {"emergency_report", "conversation_analysis"}
    ][:8]

    conversation_evidence = None
    if conversation_analysis_id:
        analysis = db.find_one("conversation_analyses", {"analysis_id": conversation_analysis_id})
        if analysis:
            conversation_evidence = {
                "analysis_id": analysis["analysis_id"],
                "channel": analysis.get("channel"),
                "risk_score": analysis.get("risk_score"),
                "verdict": analysis.get("verdict"),
                "flagged_phrases": [h.get("phrase") for h in analysis.get("highlights", [])[:12]],
                "tactics": [t.get("tactic") for t in analysis.get("tactics", [])],
                "suspect_upi_ids": analysis.get("suspect_upi_ids", []),
            }
            if not target_upi and analysis.get("suspect_upi_ids"):
                target_upi = analysis["suspect_upi_ids"][0]

    voice_evidence = None
    if voice_analysis_id:
        analysis = db.find_one("voice_analyses", {"analysis_id": voice_analysis_id})
        if analysis:
            voice_evidence = {
                "analysis_id": analysis["analysis_id"],
                "caller": analysis.get("caller"),
                "risk_score": analysis.get("risk_score"),
                "verdict": analysis.get("verdict"),
                "impersonation_claims": analysis.get("impersonation_claims", []),
                "otp_requests": analysis.get("otp_requests", []),
                "flagged_phrases": [h.get("phrase") for h in analysis.get("highlights", [])[:12]],
            }

    report: dict[str, Any] = {
        "report_id": f"RPT-{secrets.token_hex(4).upper()}",
        "session_id": session_id,
        "generated_at": now,
        "reported_by": user_id,
        "upi_id": resolved_upi,
        "target_upi": target_upi,
        "reason": reason or "Suspected fraud or coercion — emergency protection report",
        "note": note,
        "transactions_reviewed": len(txns),
        "suspicious_transactions": flagged,
        "transaction_count": len(flagged),
        "total_suspicious_amount": total_amount,
        "linked_alerts": linked_alerts,
        "conversation_evidence": conversation_evidence,
        "voice_evidence": voice_evidence,
        "bank_steps": OFFICIAL_RESOURCES["bank_steps"],
        "immediate_instructions": OFFICIAL_RESOURCES["immediate_instructions"],
        "official_resources": OFFICIAL_RESOURCES,
        "simulation_notice": OFFICIAL_RESOURCES["disclaimer"],
    }
    report["complaint_text"] = _build_complaint_text(report)

    if session_id:
        db.update_one(
            "emergency_sessions",
            {"session_id": session_id},
            {"$set": {"report": report, "report_generated_at": now}},
        )

    if create_alert and (target_upi or flagged or conversation_evidence):
        alert_id = f"ALT-{secrets.token_hex(4).upper()}"
        alert_doc = {
            "alert_id": alert_id,
            "entity_id": target_upi or resolved_upi or "emergency_report",
            "title": f"Emergency protection report {report['report_id']}",
            "risk_score": 85 if conversation_evidence or flagged else 65,
            "risk_category": "Critical Risk" if flagged or conversation_evidence else "High Risk",
            "severity": "critical",
            "status": "open",
            "source": "emergency_report",
            "reported_by": user_id,
            "report_id": report["report_id"],
            "evidence": [
                report["reason"],
                f"{len(flagged)} suspicious transaction(s) totalling INR {total_amount}",
            ] + ([f"Conversation {conversation_evidence['analysis_id']}: {conversation_evidence['verdict']}"]
                 if conversation_evidence else []),
            "recommended_action": "reject",
            "created_at": now,
        }
        db.insert_one("fraud_alerts", alert_doc)
        ws_manager.broadcast_sync("fraud_alert", alert_doc)
        report["alert_id"] = alert_id

    record_audit_log(
        user_id or "anonymous",
        "user" if user_id else "anonymous",
        "emergency_report_generated",
        "emergency_report",
        report["report_id"],
        {"target_upi": target_upi, "flagged_txns": len(flagged), "session_id": session_id},
    )
    return report


def activate_emergency(
    *,
    user_id: str | None = None,
    upi_id: str | None = None,
    scope: str = "user",
    reason: str = "Suspected fraud or coercion — temporary safety freeze",
    duration_minutes: int = 30,
    conversation_analysis_id: str | None = None,
    voice_analysis_id: str | None = None,
    target_upi: str | None = None,
    note: str | None = None,
) -> dict[str, Any]:
    """Activate an emergency protection session and immediately generate a report."""
    existing = get_active_emergency(user_id=user_id, upi_id=upi_id, scope=scope)
    if existing:
        db.update_one(
            "emergency_sessions",
            {"session_id": existing["session_id"]},
            {"$set": {"status": "deactivated", "deactivated_at": _now().isoformat()}},
        )

    now = _now()
    session_id = f"EMG-{secrets.token_hex(4).upper()}"
    expires = now + timedelta(minutes=duration_minutes)
    session: dict[str, Any] = {
        "session_id": session_id,
        "scope": scope,
        "status": "active",
        "user_id": user_id,
        "upi_id": upi_id,
        "reason": reason,
        "duration_minutes": duration_minutes,
        "activated_at": now.isoformat(),
        "expires_at": expires.isoformat(),
        "paused_outgoing_payments": True,
        "instructions": OFFICIAL_RESOURCES["immediate_instructions"],
        "bank_steps": OFFICIAL_RESOURCES["bank_steps"],
        "official_resources": OFFICIAL_RESOURCES,
    }
    db.insert_one("emergency_sessions", session)

    report = build_suspicious_transaction_report(
        user_id=user_id,
        upi_id=upi_id,
        target_upi=target_upi,
        conversation_analysis_id=conversation_analysis_id,
        voice_analysis_id=voice_analysis_id,
        reason=reason,
        note=note,
        session_id=session_id,
        create_alert=bool(target_upi or conversation_analysis_id or voice_analysis_id),
    )
    session["report"] = report
    session["report_generated_at"] = report["generated_at"]

    record_audit_log(
        user_id or "admin",
        "user" if user_id else "admin",
        "emergency_protection_activated",
        "emergency_session",
        session_id,
        {"scope": scope, "duration_minutes": duration_minutes, "reason": reason},
    )
    ws_manager.broadcast_sync(
        "emergency_protection",
        {
            "event": "activated",
            "session_id": session_id,
            "scope": scope,
            "user_id": user_id,
            "upi_id": upi_id,
            "expires_at": session["expires_at"],
            "report_id": report["report_id"],
        },
    )
    return session


def deactivate_emergency(
    *,
    session_id: str | None = None,
    user_id: str | None = None,
    upi_id: str | None = None,
) -> dict[str, Any]:
    active = get_active_emergency(user_id=user_id, upi_id=upi_id)
    if session_id and (not active or active["session_id"] != session_id):
        candidate = db.find_one("emergency_sessions", {"session_id": session_id, "status": "active"})
        if candidate:
            active = candidate
    if not active:
        return {"active": False, "message": "No active emergency protection session found."}

    db.update_one(
        "emergency_sessions",
        {"session_id": active["session_id"]},
        {"$set": {"status": "deactivated", "deactivated_at": _now().isoformat(), "paused_outgoing_payments": False}},
    )
    record_audit_log(
        user_id or active.get("user_id") or "admin",
        "user" if user_id or active.get("user_id") else "admin",
        "emergency_protection_deactivated",
        "emergency_session",
        active["session_id"],
        {},
    )
    ws_manager.broadcast_sync(
        "emergency_protection",
        {
            "event": "deactivated",
            "session_id": active["session_id"],
            "scope": active.get("scope"),
            "user_id": active.get("user_id"),
        },
    )
    return {
        "active": False,
        "session_id": active["session_id"],
        "message": "Emergency Protection Mode deactivated. Simulated outgoing payments resumed.",
    }
