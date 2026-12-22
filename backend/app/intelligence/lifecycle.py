from __future__ import annotations

from typing import Any

LIFECYCLE_STAGES = [
    {"stage": 1, "name": "Initial recruitment", "description": "Low-friction contact or task invitation."},
    {"stage": 2, "name": "Small trust payments", "description": "Small initial payouts/transfers establish perceived legitimacy."},
    {"stage": 3, "name": "Increasing payment requests", "description": "Noticeable step-up in requested transfer amounts."},
    {"stage": 4, "name": "Larger deposit requests", "description": "High-value deposits or loan-backed transfers occur."},
    {"stage": 5, "name": "Suspicious fund movement", "description": "Rapid outgoing layering across multiple accounts or merchants."},
    {"stage": 6, "name": "Withdrawal restrictions", "description": "Delayed or blocked exits / repeated fee demands."},
    {"stage": 7, "name": "Victim complaints or reports", "description": "Reports filed via KAVACH UPI or investigator queue."},
]


def detect_scam_lifecycle(
    transactions: list[dict[str, Any]],
    alerts: list[dict[str, Any]],
    crypto_txns: list[dict[str, Any]],
) -> dict[str, Any]:
    """Identifies observed stages in task-based scam progression and predicts the next stage."""
    amounts = sorted([float(t.get("amount", 0.0)) for t in transactions if t.get("status") == "completed"])
    has_small = any(a <= 1500 for a in amounts)
    has_medium = any(1500 < a <= 8000 for a in amounts)
    has_large = any(a > 8000 for a in amounts)
    has_layering = len(transactions) >= 12 and any(t.get("category") in {"loan_related", "mule_hop", "task_scam"} for t in transactions)
    has_crypto = len(crypto_txns) > 0
    has_reports = any(a.get("source") == "user_report" or a.get("severity") in {"high", "critical"} for a in alerts)

    stage_status = [
        {"stage": 1, "name": LIFECYCLE_STAGES[0]["name"], "status": "detected" if has_small else "pending", "evidence": "Baseline small-value activity detected." if has_small else "No recruitment pattern flagged."},
        {"stage": 2, "name": LIFECYCLE_STAGES[1]["name"], "status": "detected" if has_small and has_medium else "pending", "evidence": "Small initial payouts followed by mid-size requests." if (has_small and has_medium) else "Awaiting pattern."},
        {"stage": 3, "name": LIFECYCLE_STAGES[2]["name"], "status": "detected" if has_medium else "pending", "evidence": "Escalating mid-tier transfers observed." if has_medium else "Awaiting pattern."},
        {"stage": 4, "name": LIFECYCLE_STAGES[3]["name"], "status": "detected" if has_large else "pending", "evidence": "Large deposit / loan-funded transfers observed." if has_large else "Awaiting pattern."},
        {"stage": 5, "name": LIFECYCLE_STAGES[4]["name"], "status": "detected" if has_layering or has_crypto else "pending", "evidence": "Rapid multi-hop or crypto-bound fund movement observed." if (has_layering or has_crypto) else "Awaiting pattern."},
        {"stage": 6, "name": LIFECYCLE_STAGES[5]["name"], "status": "predicted" if (has_large and (has_layering or has_crypto) and not has_reports) else ("detected" if has_reports and has_crypto else "pending"), "evidence": "Common next phase after high-value layering." if (has_large and not has_reports) else "Monitoring withdrawal friction."},
        {"stage": 7, "name": LIFECYCLE_STAGES[6]["name"], "status": "detected" if has_reports else "predicted", "evidence": f"{len(alerts)} active alert(s) / report(s) recorded." if has_reports else "Early warning issued before victim escalation."},
    ]

    detected_nums = [s["stage"] for s in stage_status if s["status"] == "detected"]
    current_stage = max(detected_nums) if detected_nums else 1
    predicted_next = min(7, current_stage + 1)

    return {
        "current_stage": current_stage,
        "current_stage_name": LIFECYCLE_STAGES[current_stage - 1]["name"],
        "predicted_next_stage": predicted_next,
        "predicted_next_stage_name": LIFECYCLE_STAGES[predicted_next - 1]["name"],
        "early_warning": current_stage in {2, 3, 4},
        "stages": stage_status,
    }
