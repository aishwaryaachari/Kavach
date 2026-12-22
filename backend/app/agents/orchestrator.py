from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Any

from app.agents.specialist_agents import (
    run_alert_response_agent,
    run_crypto_intelligence_agent,
    run_investigation_report_agent,
    run_loan_fraud_agent,
    run_merchant_behaviour_agent,
    run_money_trail_agent,
    run_risk_assessment_agent,
    run_scam_dna_agent,
    run_transaction_analysis_agent,
)
from app.database import db
from app.intelligence.graph_engine import build_fraud_graph
from app.services.ws_manager import ws_manager

AGENT_REGISTRY = [
    {"agent_id": "txn_analysis", "name": "Transaction Analysis Agent", "role": "Isolation Forest & velocity anomalies"},
    {"agent_id": "merchant_behaviour", "name": "Merchant Behaviour Agent", "role": "Baseline comparison & drift detection"},
    {"agent_id": "scam_dna", "name": "Scam DNA Agent", "role": "Behavioural fingerprint similarity"},
    {"agent_id": "money_trail", "name": "Money Trail Investigation Agent", "role": "Graph flow & predictive next hops"},
    {"agent_id": "loan_fraud", "name": "Digital Loan Fraud Agent", "role": "Predatory lending & fee discrepancy checks"},
    {"agent_id": "crypto_intel", "name": "Crypto Intelligence Agent", "role": "Simulated crypto destination tracking"},
    {"agent_id": "risk_assessment", "name": "Risk Assessment Agent", "role": "Weighted explainable 0–100 scoring"},
    {"agent_id": "investigation_report", "name": "Investigation Report Agent", "role": "Structured evidence report synthesis"},
    {"agent_id": "alert_response", "name": "Alert and Response Agent", "role": "Dashboard alerts & UPI pre-pay warnings"},
]


def _check_langgraph() -> bool:
    try:
        import langgraph  # noqa: F401
        return True
    except Exception:
        return False


def run_multi_agent_investigation(entity_id: str, trigger: str = "manual") -> dict[str, Any]:
    """
    Executes the 9-agent orchestrated workflow:
    Transaction -> Merchant -> Scam DNA -> Money Trail -> Loan Fraud -> Crypto Intel
      -> Risk Assessment -> Investigation Report -> Alert & Response.
    Persists the structured result in `ai_investigations` and broadcasts updates over WS.
    """
    state: dict[str, Any] = {
        "entity_id": entity_id,
        "transactions": db.find_many("transactions", limit=1000),
        "merchants": db.find_many("merchants", limit=200),
        "users": db.find_many("users", limit=300),
        "lenders": db.find_many("lenders", limit=100),
        "loans": db.find_many("loans", limit=500),
        "pan_profiles": db.find_many("simulated_pan_profiles", limit=200),
        "relationships": db.find_many("entity_relationships", limit=1000),
        "crypto_txns": db.find_many("crypto_transactions", limit=300),
        "fingerprints": db.find_many("scam_fingerprints", limit=200),
        "findings": [],
    }
    state["graph"] = build_fraud_graph(
        state["users"],
        state["merchants"],
        state["lenders"],
        state["pan_profiles"],
        state["relationships"],
        state["crypto_txns"],
    )

    pipeline = [
        run_transaction_analysis_agent,
        run_merchant_behaviour_agent,
        run_scam_dna_agent,
        run_money_trail_agent,
        run_loan_fraud_agent,
        run_crypto_intelligence_agent,
        run_risk_assessment_agent,
        run_investigation_report_agent,
        run_alert_response_agent,
    ]

    findings_dicts: list[dict[str, Any]] = []
    for fn in pipeline:
        finding = fn(state)
        state["findings"].append(finding)
        if finding.agent_id == "money_trail":
            state["graph_risk"] = finding.structured_data.get("graph_risk", {})
        findings_dicts.append(finding.model_dump())

    assessment = state["risk_assessment"]
    inv_id = f"INV-{secrets.token_hex(4).upper()}"
    doc = {
        "investigation_id": inv_id,
        "title": f"AI Investigation: {entity_id}",
        "entity_id": entity_id,
        "trigger": trigger,
        "orchestrator": "langgraph" if _check_langgraph() else "kavach_state_graph_v1",
        "status": "open" if assessment["risk_score"] >= 45 else "unverified",
        "priority": (
            "critical" if assessment["risk_score"] >= 80
            else "high" if assessment["risk_score"] >= 60
            else "medium" if assessment["risk_score"] >= 30
            else "low"
        ),
        "risk_score": assessment["risk_score"],
        "risk_category": assessment["risk_category"],
        "recommended_action": assessment["recommended_action"],
        "alert_id": state.get("alert_id"),
        "report_markdown": state.get("report_md", ""),
        "agent_findings": findings_dicts,
        "notes": [],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    db.insert_one("ai_investigations", doc)

    ws_manager.broadcast_sync(
        "agent_investigation_complete",
        {
            "investigation_id": inv_id,
            "entity_id": entity_id,
            "risk_score": assessment["risk_score"],
            "risk_category": assessment["risk_category"],
            "alert_id": state.get("alert_id"),
        },
    )
    return doc
