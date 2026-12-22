from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Any

from app.agents.schemas import AgentFinding
from app.database import db
from app.intelligence.anomaly import analyze_entity_anomalies
from app.intelligence.graph_engine import analyze_entity_graph_risk, build_fraud_graph, trace_money_trail
from app.intelligence.merchant_drift import analyze_merchant_drift
from app.intelligence.risk_engine import compute_entity_risk_assessment
from app.intelligence.scam_dna import compare_against_known_fingerprints


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_transaction_analysis_agent(state: dict[str, Any]) -> AgentFinding:
    entity = state["entity_id"]
    txns = state["transactions"]
    res = analyze_entity_anomalies(entity, txns)
    return AgentFinding(
        agent_id="txn_analysis",
        agent_name="Transaction Analysis Agent",
        entity_id=entity,
        score=res["anomaly_score"],
        confidence=0.84 if res["total_txns"] >= 5 else 0.45,
        uncertainty="Low sample size may elevate variance." if res["total_txns"] < 5 else "Statistical outliers require contextual verification.",
        summary=(
            f"Analyzed {res['total_txns']} transactions; Isolation Forest flagged "
            f"{res['outlier_count']} outlier(s) with escalation factor {res['escalation_factor']}x."
        ),
        evidence_refs=res.get("outlier_txn_ids", [])[:5],
        structured_data=res,
        timestamp=_now(),
    )


def run_merchant_behaviour_agent(state: dict[str, Any]) -> AgentFinding:
    entity = state["entity_id"]
    merchant = next((m for m in state["merchants"] if m.get("upi_id") == entity), None)
    if not merchant:
        return AgentFinding(
            agent_id="merchant_behaviour",
            agent_name="Merchant Behaviour Agent",
            entity_id=entity,
            score=0,
            confidence=0.9,
            uncertainty="Entity is not registered as a merchant.",
            summary="No merchant baseline profile applies to this identifier.",
            structured_data={"is_merchant": False},
            timestamp=_now(),
        )
    res = analyze_merchant_drift(merchant, state["transactions"])
    return AgentFinding(
        agent_id="merchant_behaviour",
        agent_name="Merchant Behaviour Agent",
        entity_id=entity,
        score=res["drift_score"],
        confidence=0.88,
        uncertainty="Promotional spikes can mimic volume drift; out/in pass-through is weighted higher.",
        summary=(
            f"Merchant '{merchant.get('name')}' drift status is {res['status']} "
            f"({res['drift_score']}/100); out/in ratio {res['current']['out_to_in_ratio']}."
        ),
        evidence_refs=res.get("factors", [])[:4],
        structured_data=res,
        timestamp=_now(),
    )


def run_scam_dna_agent(state: dict[str, Any]) -> AgentFinding:
    entity = state["entity_id"]
    res = compare_against_known_fingerprints(entity, state["transactions"], state["fingerprints"])
    top = res["matches"][0] if res["matches"] else None
    summary = (
        f"Matched fingerprint {top['matched_fingerprint_id']} ({top['similarity_score']}% similarity: {top['pattern_label']})."
        if top
        else "No high-similarity match found against stored behavioural fingerprints."
    )
    return AgentFinding(
        agent_id="scam_dna",
        agent_name="Scam DNA Agent",
        entity_id=entity,
        score=int(round(res["top_similarity"])),
        confidence=top["confidence"] if top else 0.65,
        uncertainty="Behavioural similarity indicates possible resemblance, not confirmed shared ownership.",
        summary=summary,
        evidence_refs=[m["matched_fingerprint_id"] for m in res["matches"][:3]],
        structured_data=res,
        timestamp=_now(),
    )


def run_money_trail_agent(state: dict[str, Any]) -> AgentFinding:
    entity = state["entity_id"]
    G = state["graph"]
    graph_risk = analyze_entity_graph_risk(G, entity)
    trail = trace_money_trail(G, entity)
    return AgentFinding(
        agent_id="money_trail",
        agent_name="Money Trail Investigation Agent",
        entity_id=entity,
        score=graph_risk["graph_risk_score"],
        confidence=0.82 if trail["observed_paths"] else 0.4,
        uncertainty="Predicted future paths are probabilistic estimates, never recorded transactions.",
        summary=(
            f"Observed {len(trail['observed_paths'])} flow edge(s), {len(trail['inferred_links'])} inferred link(s), "
            f"and {len(trail['predicted_paths'])} predicted next hop(s)."
        ),
        evidence_refs=[f"{p['source']}->{p['target']}" for p in trail["observed_paths"][:5]],
        structured_data={"graph_risk": graph_risk, "trail": trail},
        timestamp=_now(),
    )


def run_loan_fraud_agent(state: dict[str, Any]) -> AgentFinding:
    entity = state["entity_id"]
    loan_txns = [
        t for t in state["transactions"]
        if (t.get("receiver_upi") == entity or t.get("sender_upi") == entity)
        and (t.get("loan_id") or t.get("category") == "loan_related")
    ]
    loan_ids = {t.get("loan_id") for t in loan_txns if t.get("loan_id")}
    related_loans = [l for l in state["loans"] if l.get("loan_id") in loan_ids]
    predatory = [l for l in related_loans if float(l.get("disbursement_gap_pct", 0)) >= 15.0 or not l.get("kfs_disclosed", True)]
    score = min(100, len(loan_txns) * 18 + len(predatory) * 28)
    return AgentFinding(
        agent_id="loan_fraud",
        agent_name="Digital Loan Fraud Agent",
        entity_id=entity,
        score=score,
        confidence=0.8 if loan_txns else 0.85,
        uncertainty="Loan-backed transfers to retail merchants require verifying borrower intent.",
        summary=(
            f"Detected {len(loan_txns)} loan-related transaction(s); "
            f"{len(predatory)} associated loan(s) show fee/disbursement or KFS risk indicators."
        ),
        evidence_refs=[l.get("loan_id") for l in predatory[:5]],
        structured_data={
            "loan_txn_count": len(loan_txns),
            "predatory_loan_count": len(predatory),
            "loan_ids": list(loan_ids)[:10],
        },
        timestamp=_now(),
    )


def run_crypto_intelligence_agent(state: dict[str, Any]) -> AgentFinding:
    entity = state["entity_id"]
    direct = [
        c for c in state["crypto_txns"]
        if c.get("source_upi") == entity or c.get("source_account_id") == entity
    ]
    trail = state.get("graph_risk", {})
    downstream = trail.get("crypto_destinations", [])
    score = min(100, len(direct) * 55 + len(downstream) * 30)
    return AgentFinding(
        agent_id="crypto_intel",
        agent_name="Crypto Intelligence Agent",
        entity_id=entity,
        score=score,
        confidence=0.86 if (direct or downstream) else 0.8,
        uncertainty="Simulated crypto exchange labels are synthetic indicators only.",
        summary=(
            f"{len(direct)} direct and {len(downstream)} downstream simulated crypto destination link(s) detected."
        ),
        evidence_refs=[c.get("crypto_txn_id") for c in direct[:5]] + list(downstream[:3]),
        structured_data={"direct_crypto_txns": direct[:5], "downstream_destinations": downstream},
        timestamp=_now(),
    )


def run_risk_assessment_agent(state: dict[str, Any]) -> AgentFinding:
    entity = state["entity_id"]
    assessment = compute_entity_risk_assessment(entity, persist=True)
    state["risk_assessment"] = assessment
    return AgentFinding(
        agent_id="risk_assessment",
        agent_name="Risk Assessment Agent",
        entity_id=entity,
        score=assessment["risk_score"],
        confidence=assessment["confidence"],
        uncertainty="Hybrid weighted score flags suspicious behaviour for review; not proof of criminal conduct.",
        summary=assessment["explanation"],
        evidence_refs=assessment["evidence"][:5],
        structured_data={
            "assessment_id": assessment["assessment_id"],
            "risk_category": assessment["risk_category"],
            "recommended_action": assessment["recommended_action"],
            "contributing_factors": assessment["contributing_factors"],
        },
        timestamp=_now(),
    )


def run_investigation_report_agent(state: dict[str, Any]) -> AgentFinding:
    entity = state["entity_id"]
    assessment = state["risk_assessment"]
    findings: list[AgentFinding] = state["findings"]
    highlights = [f"- **{f.agent_name}** ({f.score}/100): {f.summary}" for f in findings]
    report_md = (
        f"### KAVACH AI Investigation Report — `{entity}`\n\n"
        f"**Risk Score:** {assessment['risk_score']}/100 ({assessment['risk_category']})\n"
        f"**Policy Action:** `{assessment['recommended_action'].upper()}`\n\n"
        f"#### Specialist Agent Findings\n"
        + "\n".join(highlights)
        + "\n\n#### Key Evidence\n"
        + "\n".join(f"- {e}" for e in assessment["evidence"][:6])
        + "\n\n> *Note: Findings identify suspicious behavioural patterns for investigator review and do not establish criminal guilt.*"
    )
    state["report_md"] = report_md
    return AgentFinding(
        agent_id="investigation_report",
        agent_name="Investigation Report Agent",
        entity_id=entity,
        score=assessment["risk_score"],
        confidence=assessment["confidence"],
        uncertainty="Narrative strictly summarizes structured evidence from upstream agents.",
        summary=f"Generated structured investigation report for {entity} ({assessment['risk_category']}).",
        evidence_refs=[assessment["assessment_id"]],
        structured_data={"report_markdown": report_md},
        timestamp=_now(),
    )


def run_alert_response_agent(state: dict[str, Any]) -> AgentFinding:
    entity = state["entity_id"]
    assessment = state["risk_assessment"]
    score = assessment["risk_score"]
    alert_id = None
    if score >= 45:
        severity = "critical" if score >= 80 else ("high" if score >= 60 else "medium")
        existing = db.find_one("fraud_alerts", {"entity_id": entity, "status": "open"})
        if existing:
            alert_id = existing["alert_id"]
            db.update_one(
                "fraud_alerts",
                {"alert_id": alert_id},
                {
                    "$set": {
                        "risk_score": score,
                        "severity": severity,
                        "risk_category": assessment["risk_category"],
                        "evidence": assessment["evidence"][:6],
                        "recommended_action": assessment["recommended_action"],
                        "updated_at": _now(),
                    }
                },
            )
        else:
            alert_id = f"ALT-{secrets.token_hex(4).upper()}"
            db.insert_one(
                "fraud_alerts",
                {
                    "alert_id": alert_id,
                    "entity_id": entity,
                    "title": f"Suspicious activity indicators on {entity}",
                    "risk_score": score,
                    "risk_category": assessment["risk_category"],
                    "severity": severity,
                    "status": "open",
                    "source": "multi_agent_pipeline",
                    "evidence": assessment["evidence"][:6],
                    "recommended_action": assessment["recommended_action"],
                    "created_at": _now(),
                },
            )
    state["alert_id"] = alert_id
    return AgentFinding(
        agent_id="alert_response",
        agent_name="Alert and Response Agent",
        entity_id=entity,
        score=score,
        confidence=0.92,
        uncertainty="Alert thresholds are policy-configurable.",
        summary=(
            f"Published/updated alert {alert_id} and notified KAVACH UPI pre-payment interception policy ({assessment['recommended_action']})."
            if alert_id
            else f"No alert required; entity {entity} scored {score}/100 (below warning threshold)."
        ),
        evidence_refs=[alert_id] if alert_id else [],
        structured_data={"alert_id": alert_id, "policy_action": assessment["recommended_action"]},
        timestamp=_now(),
    )
