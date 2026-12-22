from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Any

import numpy as np


def _hour_of(ts: str | None) -> int:
    if not ts:
        return 12
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).hour
    except Exception:
        return 12


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    va = np.array(a, dtype=float)
    vb = np.array(b, dtype=float)
    na = np.linalg.norm(va)
    nb = np.linalg.norm(vb)
    if na == 0 or nb == 0:
        return 0.0
    return float(np.dot(va, vb) / (na * nb))


def compute_behavioral_fingerprint(
    entity_upi: str,
    transactions: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Computes a behavioural Scam DNA fingerprint independent of identifiers
    (UPI ID, phone, account number, or merchant name).
    """
    incoming = [t for t in transactions if t.get("receiver_upi") == entity_upi]
    outgoing = [t for t in transactions if t.get("sender_upi") == entity_upi]
    all_t = incoming + outgoing

    if not all_t:
        return {
            "fingerprint_id": f"DNA-{hashlib.sha1(entity_upi.encode()).hexdigest()[:8].upper()}",
            "entity_id": entity_upi,
            "vector": [0.0] * 8,
            "traits": {},
            "txn_count": 0,
        }

    in_vol = sum(float(t.get("amount", 0.0)) for t in incoming)
    out_vol = sum(float(t.get("amount", 0.0)) for t in outgoing)
    avg_amt = float(np.mean([float(t.get("amount", 0.0)) for t in all_t]))
    out_in_ratio = min(3.0, (out_vol / in_vol)) if in_vol > 0 else (2.0 if out_vol > 0 else 0.0)
    unique_senders = len({t.get("sender_upi") for t in incoming})
    unique_receivers = len({t.get("receiver_upi") for t in outgoing})
    night_ratio = sum(1 for t in all_t if _hour_of(t.get("timestamp")) in {0, 1, 2, 3, 4, 23}) / len(all_t)
    loan_ratio = sum(1 for t in all_t if t.get("loan_id") or t.get("category") == "loan_related") / len(all_t)
    crypto_ratio = sum(1 for t in all_t if t.get("category") == "crypto_transfer") / len(all_t)

    # Escalation: last half vs first half average
    sorted_t = sorted(all_t, key=lambda x: str(x.get("timestamp", "")))
    mid = max(1, len(sorted_t) // 2)
    early_avg = float(np.mean([float(t.get("amount", 0.0)) for t in sorted_t[:mid]])) or 1.0
    late_avg = float(np.mean([float(t.get("amount", 0.0)) for t in sorted_t[mid:]])) if len(sorted_t) > mid else early_avg
    escalation = min(5.0, late_avg / early_avg)

    # Normalized 8D behavioral DNA vector
    vector = [
        round(min(1.0, len(all_t) / 20.0), 4),            # Frequency
        round(min(1.0, np.log1p(avg_amt) / 11.5), 4),     # Amount scale
        round(min(1.0, out_in_ratio / 1.5), 4),           # Pass-through ratio
        round(min(1.0, night_ratio), 4),                  # Late-night ratio
        round(min(1.0, unique_senders / 10.0), 4),        # Fan-in breadth
        round(min(1.0, unique_receivers / 8.0), 4),       # Fan-out breadth
        round(min(1.0, (escalation - 0.5) / 4.5), 4),     # Escalation slope
        round(min(1.0, loan_ratio + crypto_ratio), 4),    # High-risk channel mix
    ]

    return {
        "fingerprint_id": f"DNA-{hashlib.sha1(entity_upi.encode()).hexdigest()[:8].upper()}",
        "entity_id": entity_upi,
        "vector": vector,
        "txn_count": len(all_t),
        "traits": {
            "avg_amount": round(avg_amt, 2),
            "out_to_in_ratio": round(out_in_ratio, 2),
            "unique_senders": unique_senders,
            "unique_receivers": unique_receivers,
            "night_activity_pct": round(night_ratio * 100, 1),
            "loan_mix_pct": round(loan_ratio * 100, 1),
            "crypto_mix_pct": round(crypto_ratio * 100, 1),
            "escalation_factor": round(escalation, 2),
        },
    }


def compare_against_known_fingerprints(
    entity_upi: str,
    transactions: list[dict[str, Any]],
    stored_fingerprints: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compares an entity's behavioural DNA against known suspicious fingerprints."""
    fp = compute_behavioral_fingerprint(entity_upi, transactions)
    matches: list[dict[str, Any]] = []
    trait_labels = [
        "Transaction frequency",
        "Average amount scale",
        "Incoming/outgoing pass-through",
        "Time-of-day pattern",
        "Unique sender fan-in",
        "Unique receiver fan-out",
        "Amount escalation pattern",
        "Loan/crypto channel mix",
    ]

    for ref in stored_fingerprints:
        if ref.get("entity_id") == entity_upi:
            continue
        ref_vec = ref.get("vector") or []
        if len(ref_vec) != len(fp["vector"]):
            continue
        sim = _cosine_similarity(fp["vector"], ref_vec)
        if sim >= 0.72:
            matching_chars = [
                label
                for label, a, b in zip(trait_labels, fp["vector"], ref_vec)
                if abs(a - b) <= 0.22 and max(a, b) >= 0.2
            ]
            matches.append(
                {
                    "matched_fingerprint_id": ref.get("fingerprint_id"),
                    "matched_entity_id": ref.get("entity_id"),
                    "pattern_label": ref.get("pattern_label", "Suspicious behavioural template"),
                    "similarity_score": round(sim * 100, 1),
                    "confidence": round(min(0.95, max(0.35, sim - 0.08)), 2),
                    "matching_characteristics": matching_chars,
                    "disclaimer": (
                        "Similarity indicates a possible behavioural resemblance, "
                        "not proof that both accounts share the same operator."
                    ),
                }
            )

    matches.sort(key=lambda x: x["similarity_score"], reverse=True)
    top_sim = matches[0]["similarity_score"] if matches else 0.0
    return {
        "fingerprint": fp,
        "top_similarity": top_sim,
        "matches": matches[:5],
    }
