from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.models.schemas import LoanXRayRequest

SENSITIVE_PERMISSIONS = {
    "READ_CONTACTS",
    "READ_SMS",
    "READ_CALL_LOG",
    "ACCESS_FINE_LOCATION",
    "READ_EXTERNAL_STORAGE",
    "CAMERA_BACKGROUND",
    "INSTALLED_APPS",
}


def calculate_effective_apr(
    advertised_amount: float,
    disbursed_amount: float,
    processing_fee: float,
    stated_apr: float,
    tenure_days: int,
) -> float:
    """Estimates annualized effective cost including fee deduction."""
    if disbursed_amount <= 0 or tenure_days <= 0:
        return stated_apr
    upfront_gap = max(0.0, advertised_amount - disbursed_amount)
    interest_component = (stated_apr / 100.0) * advertised_amount * (tenure_days / 365.0)
    total_cost = max(upfront_gap, processing_fee) + interest_component
    return round((total_cost / disbursed_amount) * (365.0 / tenure_days) * 100.0, 2)


def run_loan_app_xray(req: LoanXRayRequest) -> dict[str, Any]:
    """
    Evidence-based Digital Loan App X-Ray analyzer.
    Explicitly avoids labeling an app fraudulent solely due to high charges
    or unusual permissions; returns transparent risk indicators.
    """
    indicators: list[dict[str, Any]] = []
    score = 0

    if not req.regulated_entity:
        score += 22
        indicators.append(
            {
                "factor": "Unverified Regulatory Association",
                "severity": "high",
                "weight": 22,
                "evidence": f"{req.app_name} is not linked to a verified regulated lending entity in the simulation registry.",
            }
        )
    else:
        indicators.append(
            {
                "factor": "Regulated Entity Association",
                "severity": "positive",
                "weight": 0,
                "evidence": "Associated with a registered synthetic regulated entity.",
            }
        )

    risky_perms = [p for p in req.disclosed_permissions if p in SENSITIVE_PERMISSIONS]
    if len(risky_perms) >= 3:
        w = min(22, 8 + len(risky_perms) * 3)
        score += w
        indicators.append(
            {
                "factor": "Excessive Sensitive Device Permissions",
                "severity": "high",
                "weight": w,
                "evidence": f"Requests {len(risky_perms)} sensitive permissions: {', '.join(risky_perms)}.",
            }
        )
    elif risky_perms:
        score += 6
        indicators.append(
            {
                "factor": "Elevated Permissions Requested",
                "severity": "medium",
                "weight": 6,
                "evidence": f"Requests sensitive permission(s): {', '.join(risky_perms)}.",
            }
        )

    if not req.privacy_policy_present:
        score += 10
        indicators.append(
            {
                "factor": "Missing Privacy Policy Disclosure",
                "severity": "medium",
                "weight": 10,
                "evidence": "No verifiable privacy policy link or data-retention notice was provided.",
            }
        )

    if not req.kfs_disclosed:
        score += 16
        indicators.append(
            {
                "factor": "Missing Key Fact Statement (KFS)",
                "severity": "high",
                "weight": 16,
                "evidence": "Standardized Key Fact Statement disclosing total cost and repayment schedule is absent.",
            }
        )

    disbursement_gap = max(0.0, req.advertised_amount - req.disbursed_amount)
    gap_pct = (disbursement_gap / req.advertised_amount * 100.0) if req.advertised_amount > 0 else 0.0
    if gap_pct >= 15.0:
        w = 20 if gap_pct >= 25.0 else 14
        score += w
        indicators.append(
            {
                "factor": "Disbursed vs Advertised Amount Discrepancy",
                "severity": "high" if gap_pct >= 25.0 else "medium",
                "weight": w,
                "evidence": (
                    f"Advertised ₹{req.advertised_amount:,.0f} but only ₹{req.disbursed_amount:,.0f} "
                    f"disbursed ({gap_pct:.1f}% deduction / fee gap)."
                ),
            }
        )

    eff_apr = req.effective_apr or calculate_effective_apr(
        req.advertised_amount,
        req.disbursed_amount,
        req.processing_fee,
        req.advertised_apr,
        req.tenure_days,
    )
    if eff_apr >= 60.0:
        score += 16
        indicators.append(
            {
                "factor": "Very High Effective APR",
                "severity": "high",
                "weight": 16,
                "evidence": (
                    f"Estimated effective APR is {eff_apr:.1f}% (advertised: {req.advertised_apr:.1f}%). "
                    "High APR alone is not proof of fraud, but warrants disclosure review."
                ),
            }
        )
    elif eff_apr >= 36.0:
        score += 8
        indicators.append(
            {
                "factor": "Elevated Effective APR",
                "severity": "medium",
                "weight": 8,
                "evidence": f"Estimated effective APR is {eff_apr:.1f}% over {req.tenure_days} days.",
            }
        )

    if not req.repayment_terms_clear:
        score += 10
        indicators.append(
            {
                "factor": "Unclear Repayment Conditions",
                "severity": "medium",
                "weight": 10,
                "evidence": "Penal charges, grace period, or repayment destination lack clear disclosure.",
            }
        )

    score = max(0, min(100, score))
    if score >= 80:
        category = "Critical Risk"
        recommendation = "Avoid proceeding until lender identity, KFS, and disbursement deductions are independently verified."
    elif score >= 60:
        category = "High Risk"
        recommendation = "Flag for investigator review; multiple predatory-lending risk indicators observed."
    elif score >= 30:
        category = "Medium Risk"
        recommendation = "Proceed with caution and verify exact fee schedule and repayment terms."
    else:
        category = "Low Risk"
        recommendation = "Disclosures appear broadly transparent; continue normal monitoring."

    return {
        "app_name": req.app_name,
        "lender_id": req.lender_id,
        "risk_score": score,
        "risk_category": category,
        "effective_apr": eff_apr,
        "advertised_apr": req.advertised_apr,
        "disbursement_gap_amount": round(disbursement_gap, 2),
        "disbursement_gap_pct": round(gap_pct, 1),
        "sensitive_permissions_flagged": risky_perms,
        "indicators": indicators,
        "recommendation": recommendation,
        "disclaimer": (
            "Risk indicators highlight potential lending anomalies for review; "
            "they do not automatically prove fraudulent or illegal conduct."
        ),
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
    }
