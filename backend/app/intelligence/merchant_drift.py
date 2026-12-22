from __future__ import annotations

from datetime import datetime
from typing import Any


def _hour_of(ts: str | None) -> int:
    if not ts:
        return 12
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).hour
    except Exception:
        return 12


def analyze_merchant_drift(
    merchant: dict[str, Any],
    transactions: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Compares a merchant's current activity against its historical baseline.
    Never labels a merchant fraudulent solely because transaction volume rises.
    """
    upi = merchant.get("upi_id", "")
    baseline = merchant.get("baseline") or {
        "avg_txn_value": 450.0,
        "avg_daily_volume": 8000.0,
        "avg_unique_senders": 12,
        "typical_hours": [8, 21],
        "out_to_in_ratio": 0.15,
    }

    incoming = [t for t in transactions if t.get("receiver_upi") == upi and t.get("status") == "completed"]
    outgoing = [t for t in transactions if t.get("sender_upi") == upi and t.get("status") == "completed"]

    in_vol = sum(float(t.get("amount", 0.0)) for t in incoming)
    out_vol = sum(float(t.get("amount", 0.0)) for t in outgoing)
    avg_val = (in_vol / len(incoming)) if incoming else 0.0
    unique_senders = len({t.get("sender_upi") for t in incoming})
    out_in_ratio = (out_vol / in_vol) if in_vol > 0 else 0.0
    loan_incoming = [t for t in incoming if t.get("loan_id") or t.get("category") == "loan_related"]
    start_h, end_h = baseline.get("typical_hours", [8, 21])
    off_hours = [t for t in incoming + outgoing if _hour_of(t.get("timestamp")) < start_h or _hour_of(t.get("timestamp")) > end_h]

    val_ratio = avg_val / max(1.0, float(baseline.get("avg_txn_value", 450.0)))
    vol_ratio = in_vol / max(1.0, float(baseline.get("avg_daily_volume", 8000.0)))
    sender_ratio = unique_senders / max(1.0, float(baseline.get("avg_unique_senders", 12)))
    ratio_delta = max(0.0, out_in_ratio - float(baseline.get("out_to_in_ratio", 0.15)))

    score = 0.0
    factors: list[str] = []

    if val_ratio >= 2.2:
        score += min(28.0, (val_ratio - 1.5) * 10.0)
        factors.append(
            f"Average incoming value jumped {val_ratio:.1f}x above baseline "
            f"(₹{baseline.get('avg_txn_value', 450):,.0f} → ₹{avg_val:,.0f})."
        )
    if vol_ratio >= 2.5:
        score += min(18.0, (vol_ratio - 1.5) * 5.0)
        factors.append(
            f"Observed incoming volume is {vol_ratio:.1f}x baseline "
            f"(₹{in_vol:,.0f} vs ₹{baseline.get('avg_daily_volume', 8000):,.0f})."
        )
    if out_in_ratio >= 0.65 and out_vol >= 5000:
        score += min(26.0, ratio_delta * 35.0)
        factors.append(
            f"Rapid outgoing fund pass-through: out/in ratio is {out_in_ratio:.2f} "
            f"(baseline: {baseline.get('out_to_in_ratio', 0.15):.2f})."
        )
    if loan_incoming:
        score += min(24.0, 10.0 + len(loan_incoming) * 3.5)
        factors.append(
            f"Merchant received {len(loan_incoming)} loan-related transfer(s) inconsistent with category '{merchant.get('category', 'retail')}'."
        )
    if off_hours and len(off_hours) >= 2:
        score += min(12.0, len(off_hours) * 3.0)
        factors.append(
            f"{len(off_hours)} transactions occurred outside typical business hours ({start_h:02d}:00–{end_h:02d}:00)."
        )

    drift_score = int(max(0, min(100, round(score))))
    status = "critical_drift" if drift_score >= 70 else "elevated_drift" if drift_score >= 40 else "normal"

    return {
        "merchant_id": merchant.get("merchant_id"),
        "merchant_name": merchant.get("name"),
        "upi_id": upi,
        "category": merchant.get("category"),
        "drift_score": drift_score,
        "status": status,
        "baseline": baseline,
        "current": {
            "incoming_volume": round(in_vol, 2),
            "outgoing_volume": round(out_vol, 2),
            "avg_txn_value": round(avg_val, 2),
            "unique_senders": unique_senders,
            "incoming_count": len(incoming),
            "outgoing_count": len(outgoing),
            "out_to_in_ratio": round(out_in_ratio, 2),
            "loan_incoming_count": len(loan_incoming),
            "off_hours_count": len(off_hours),
        },
        "ratios": {
            "value_ratio": round(val_ratio, 2),
            "volume_ratio": round(vol_ratio, 2),
            "sender_ratio": round(sender_ratio, 2),
        },
        "factors": factors,
        "note": (
            "Behavioural drift alone does not prove fraud; seasonal sales or promotions "
            "can raise volume. Outgoing pass-through and category mismatch carry higher investigative weight."
        ),
    }
