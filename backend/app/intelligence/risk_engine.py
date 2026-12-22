from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Any

from app.config import settings
from app.database import db
from app.intelligence.anomaly import analyze_entity_anomalies
from app.intelligence.graph_engine import analyze_entity_graph_risk, build_fraud_graph
from app.intelligence.merchant_drift import analyze_merchant_drift
from app.intelligence.scam_dna import compare_against_known_fingerprints


def categorize_score(score: int) -> str:
    if score >= 80:
        return "Critical Risk"
    if score >= 60:
        return "High Risk"
    if score >= 30:
        return "Medium Risk"
    return "Low Risk"


def decide_policy_action(score: int) -> str:
    if score >= settings.reject_threshold:
        return "reject"
    if score >= settings.hold_threshold:
        return "hold"
    if score >= settings.warn_threshold:
        return "warn"
    return "allow"


def compute_entity_risk_assessment(
    entity_upi: str,
    amount: float | None = None,
    *,
    persist: bool = True,
) -> dict[str, Any]:
    """
    Deterministic, explainable 0–100 weighted risk engine combining:
    - Isolation Forest & statistical anomalies
    - Merchant behaviour drift
    - Scam DNA behavioural similarity
    - Cross-domain NetworkX graph risk
    - Digital lending risk indicators
    - Simulated crypto destination links
    - Controlled investigator feedback adjustments
    """
    transactions = db.find_many("transactions", limit=1000)
    merchants = db.find_many("merchants", limit=200)
    users = db.find_many("users", limit=300)
    lenders = db.find_many("lenders", limit=100)
    loans = db.find_many("loans", limit=500)
    pan_profiles = db.find_many("simulated_pan_profiles", limit=200)
    relationships = db.find_many("entity_relationships", limit=1000)
    crypto_txns = db.find_many("crypto_transactions", limit=300)
    fingerprints = db.find_many("scam_fingerprints", limit=200)
    feedback = db.find_many("investigation_feedback", limit=300)
    alerts = db.find_many("fraud_alerts", {"entity_id": entity_upi}, limit=100)

    # 1. Anomaly detection (Isolation Forest + escalation)
    anom = analyze_entity_anomalies(entity_upi, transactions)
    txn_score = anom["anomaly_score"]

    # 2. Merchant drift
    merchant = next((m for m in merchants if m.get("upi_id") == entity_upi), None)
    drift_res = analyze_merchant_drift(merchant, transactions) if merchant else None
    drift_score = drift_res["drift_score"] if drift_res else 0

    # 3. Scam DNA similarity
    dna_res = compare_against_known_fingerprints(entity_upi, transactions, fingerprints)
    dna_score = int(round(dna_res["top_similarity"]))

    # 4. Graph risk
    prelim_risk = {entity_upi: max(txn_score, drift_score)}
    for a in alerts:
        aid = a.get("entity_id")
        if aid:
            prelim_risk[aid] = max(prelim_risk.get(aid, 0), int(a.get("risk_score", 60)))
    G = build_fraud_graph(users, merchants, lenders, pan_profiles, relationships, crypto_txns, prelim_risk)
    graph_res = analyze_entity_graph_risk(G, entity_upi)
    graph_score = graph_res["graph_risk_score"]

    # Detect freshly rotated alias UPI IDs linked to an unregulated/suspicious lending cluster
    rotating_alias_links = [
        rel for rel in relationships
        if (rel.get("target_id") == entity_upi or rel.get("source_id") == entity_upi)
        and rel.get("evidence_source") == "rotating_alias_sim"
    ]
    is_rotating_alias = bool(rotating_alias_links)
    if is_rotating_alias:
        graph_score = max(graph_score, 85)

    # 5. Loan-related risk
    entity_loan_txns = [
        t for t in transactions
        if (t.get("receiver_upi") == entity_upi or t.get("sender_upi") == entity_upi)
        and (t.get("loan_id") or t.get("category") == "loan_related")
    ]
    predatory_loan_count = sum(1 for l in loans if float(l.get("disbursement_gap_pct", 0)) >= 15.0)
    loan_score = min(100, len(entity_loan_txns) * 20 + (20 if entity_loan_txns and predatory_loan_count > 0 else 0))

    # 6. Crypto destination risk
    entity_crypto = [
        c for c in crypto_txns
        if c.get("source_upi") == entity_upi or c.get("source_account_id") == entity_upi
    ]
    crypto_score = min(100, len(entity_crypto) * 55 + (30 if graph_res.get("crypto_destinations") else 0))

    # 7. Controlled feedback adjustment
    alert_ids = {a.get("alert_id") for a in alerts}
    confirmed = sum(1 for f in feedback if f.get("alert_id") in alert_ids and f.get("label") == "confirmed_suspicious")
    false_pos = sum(1 for f in feedback if f.get("alert_id") in alert_ids and f.get("label") == "false_positive")
    feedback_score = max(0, min(100, 50 + confirmed * 30 - false_pos * 35)) if (confirmed or false_pos) else 0

    weighted = (
        txn_score * settings.weight_txn_anomaly
        + drift_score * settings.weight_merchant_drift
        + dna_score * settings.weight_scam_dna
        + graph_score * settings.weight_graph_risk
        + loan_score * settings.weight_loan_risk
        + crypto_score * settings.weight_crypto_risk
        + (feedback_score * settings.weight_feedback_adj if (confirmed or false_pos) else 0.0)
    )

    # Contextual boost if proposed payment is unusually large for high-risk recipient
    if amount is not None and amount >= 10000 and max(drift_score, txn_score, graph_score) >= 50:
        weighted += 10.0

    # Mild floor boost when an entity has multiple high-signal engines firing simultaneously
    high_signals = sum(1 for s in [txn_score, drift_score, dna_score, graph_score, crypto_score] if s >= 60)
    if is_rotating_alias:
        weighted = max(weighted, 74.0)
    elif high_signals >= 3:
        weighted = max(weighted, 78.0)
    elif high_signals >= 2:
        weighted = max(weighted, 62.0)

    final_score = int(max(0, min(100, round(weighted))))
    category = categorize_score(final_score)
    action = decide_policy_action(final_score)

    contributing_factors = [
        {"name": "Transaction Anomaly (Isolation Forest)", "score": txn_score, "weight": settings.weight_txn_anomaly},
        {"name": "Merchant Behaviour Drift", "score": drift_score, "weight": settings.weight_merchant_drift},
        {"name": "Scam DNA Similarity", "score": dna_score, "weight": settings.weight_scam_dna},
        {"name": "Cross-Domain Graph Risk", "score": graph_score, "weight": settings.weight_graph_risk},
        {"name": "Digital Lending Exposure", "score": loan_score, "weight": settings.weight_loan_risk},
        {"name": "Simulated Crypto Links", "score": crypto_score, "weight": settings.weight_crypto_risk},
    ]
    if confirmed or false_pos:
        contributing_factors.append(
            {"name": "Investigator Feedback Adjustment", "score": feedback_score, "weight": settings.weight_feedback_adj}
        )

    evidence: list[str] = []
    evidence.extend(anom.get("evidence", []))
    if drift_res:
        evidence.extend(drift_res.get("factors", []))
    if dna_res.get("matches"):
        top = dna_res["matches"][0]
        evidence.append(
            f"Scam DNA similarity of {top['similarity_score']}% against fingerprint {top['matched_fingerprint_id']} "
            f"({top['pattern_label']})."
        )
    evidence.extend(graph_res.get("evidence", []))
    if is_rotating_alias:
        evidence.insert(0, "This UPI ID was newly generated and is linked to an unverified lending network.")
        evidence.insert(1, "Rotating payment identifiers are commonly used to bypass static blocklists.")
    if entity_crypto:
        evidence.append(f"{len(entity_crypto)} direct simulated transfer(s) to crypto exchange destination(s).")
    if false_pos:
        evidence.append(f"Adjusted downward using {false_pos} prior false-positive review(s).")

    if not evidence:
        evidence.append("No significant behavioural or network anomalies detected in current simulation records.")

    confidence = round(min(0.96, 0.45 + 0.1 * len(evidence) * 0.7), 2)
    explanation = (
        f"Risk score {final_score}/100 ({category}). "
        + (" ".join(evidence[:3]))
        + " Note: Risk indicators reflect suspicious behaviour patterns, not confirmed proof of fraud."
    )

    assessment = {
        "assessment_id": f"RSK-{secrets.token_hex(4).upper()}",
        "entity_id": entity_upi,
        "risk_score": final_score,
        "risk_category": category,
        "confidence": confidence,
        "recommended_action": action,
        "contributing_factors": contributing_factors,
        "evidence": evidence,
        "explanation": explanation,
        "scam_dna_matches": dna_res.get("matches", []),
        "drift_summary": drift_res,
        "graph_summary": {
            "in_degree": graph_res.get("in_degree", 0),
            "out_degree": graph_res.get("out_degree", 0),
            "flagged_neighbors": graph_res.get("flagged_neighbors", []),
            "crypto_destinations": graph_res.get("crypto_destinations", []),
        },
        "model_version": "kavach-hybrid-v1.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    if persist:
        db.insert_one("risk_assessments", assessment)
        if merchant:
            db.update_one("merchants", {"merchant_id": merchant["merchant_id"]}, {"$set": {"drift_score": drift_score, "risk_score": final_score}})
    return assessment
