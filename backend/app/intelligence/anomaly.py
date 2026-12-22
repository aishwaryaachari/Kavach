from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest


def _hour_of(ts: str | None) -> int:
    if not ts:
        return 12
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).hour
    except Exception:
        return 12


def analyze_entity_anomalies(
    entity_upi: str,
    transactions: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Runs Isolation Forest over transaction feature vectors plus velocity /
    escalation statistics for the target entity.
    """
    if not transactions:
        return {
            "entity_id": entity_upi,
            "anomaly_score": 0,
            "outlier_count": 0,
            "total_txns": 0,
            "velocity_ratio": 1.0,
            "evidence": [],
        }

    entity_txns = [
        t for t in transactions if t.get("receiver_upi") == entity_upi or t.get("sender_upi") == entity_upi
    ]
    if not entity_txns:
        return {
            "entity_id": entity_upi,
            "anomaly_score": 0,
            "outlier_count": 0,
            "total_txns": 0,
            "velocity_ratio": 1.0,
            "evidence": [],
        }

    # Build global feature matrix for Isolation Forest
    def feat(t: dict[str, Any]) -> list[float]:
        amt = float(t.get("amount", 0.0))
        hr = _hour_of(t.get("timestamp"))
        is_loan = 1.0 if t.get("loan_id") or t.get("category") == "loan_related" else 0.0
        is_crypto = 1.0 if t.get("category") == "crypto_transfer" else 0.0
        return [np.log1p(max(0.0, amt)), float(hr), is_loan, is_crypto]

    all_X = np.array([feat(t) for t in transactions], dtype=float)
    outlier_txn_ids: set[str] = set()
    if len(transactions) >= 8:
        model = IsolationForest(n_estimators=80, contamination=0.15, random_state=42)
        preds = model.fit_predict(all_X)
        for t, p in zip(transactions, preds):
            if p == -1:
                outlier_txn_ids.add(str(t.get("txn_id")))

    entity_outliers = [t for t in entity_txns if str(t.get("txn_id")) in outlier_txn_ids]
    amounts = [float(t.get("amount", 0.0)) for t in entity_txns]
    avg_amt = float(np.mean(amounts)) if amounts else 0.0
    max_amt = float(np.max(amounts)) if amounts else 0.0
    global_avg = float(np.mean([float(t.get("amount", 0.0)) for t in transactions])) if transactions else 1.0

    recent_slice = entity_txns[-max(3, len(entity_txns) // 3) :]
    earlier_slice = entity_txns[: max(1, len(entity_txns) - len(recent_slice))]
    recent_avg = float(np.mean([float(t.get("amount", 0.0)) for t in recent_slice]))
    earlier_avg = float(np.mean([float(t.get("amount", 0.0)) for t in earlier_slice])) or 1.0
    escalation = recent_avg / earlier_avg

    night_txns = [t for t in entity_txns if _hour_of(t.get("timestamp")) in {0, 1, 2, 3, 4, 23}]
    loan_txns = [t for t in entity_txns if t.get("loan_id") or t.get("category") == "loan_related"]

    outlier_ratio = len(entity_outliers) / max(1, len(entity_txns))
    score = 0.0
    score += min(45.0, outlier_ratio * 90.0)
    score += min(25.0, max(0.0, (escalation - 1.3) * 12.0))
    score += min(15.0, (len(night_txns) / max(1, len(entity_txns))) * 40.0)
    score += min(15.0, (len(loan_txns) / max(1, len(entity_txns))) * 30.0)
    if max_amt > global_avg * 4:
        score += 12.0

    evidence: list[str] = []
    if entity_outliers:
        evidence.append(
            f"Isolation Forest flagged {len(entity_outliers)}/{len(entity_txns)} transactions as statistical outliers."
        )
    if escalation >= 2.0:
        evidence.append(
            f"Transaction amounts escalated {escalation:.1f}x compared to earlier activity "
            f"(₹{earlier_avg:,.0f} → ₹{recent_avg:,.0f})."
        )
    if night_txns:
        evidence.append(
            f"{len(night_txns)} transactions occurred during unusual late-night hours (23:00–04:59)."
        )
    if loan_txns:
        evidence.append(
            f"{len(loan_txns)} loan-related transfers detected on this identifier."
        )

    return {
        "entity_id": entity_upi,
        "anomaly_score": int(max(0, min(100, round(score)))),
        "outlier_count": len(entity_outliers),
        "outlier_txn_ids": [t.get("txn_id") for t in entity_outliers[:10]],
        "total_txns": len(entity_txns),
        "avg_amount": round(avg_amt, 2),
        "max_amount": round(max_amt, 2),
        "escalation_factor": round(escalation, 2),
        "night_txn_count": len(night_txns),
        "loan_txn_count": len(loan_txns),
        "evidence": evidence,
    }
