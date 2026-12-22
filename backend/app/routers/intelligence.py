from __future__ import annotations

from fastapi import APIRouter

from app.config import settings
from app.database import db
from app.intelligence.graph_engine import build_fraud_graph, export_cytoscape_graph, trace_money_trail
from app.intelligence.lifecycle import detect_scam_lifecycle
from app.intelligence.merchant_drift import analyze_merchant_drift
from app.intelligence.risk_engine import compute_entity_risk_assessment
from app.intelligence.scam_dna import compare_against_known_fingerprints

router = APIRouter(prefix="/api/intelligence", tags=["Fraud Intelligence"])


@router.get("/overview")
def executive_overview():
    txns = db.find_many("transactions", limit=2000)
    alerts = db.find_many("fraud_alerts", limit=500)
    merchants = db.find_many("merchants", limit=200)
    loans = db.find_many("loans", limit=500)
    investigations = db.find_many("ai_investigations", limit=200)
    crypto = db.find_many("crypto_transactions", limit=200)

    total_volume = round(sum(float(t.get("amount", 0.0)) for t in txns), 2)
    suspicious_txns = [t for t in txns if int(t.get("risk_score", 0)) >= 50]
    flagged_merchants = [m for m in merchants if int(m.get("risk_score", 0)) >= 50 or int(m.get("drift_score", 0)) >= 40]
    suspicious_loans = [l for l in loans if float(l.get("disbursement_gap_pct", 0)) >= 15.0 or not l.get("kfs_disclosed", True)]
    active_inv = [i for i in investigations if i.get("status") in {"open", "in_review"}]
    high_risk_accounts = len({a.get("entity_id") for a in alerts if int(a.get("risk_score", 0)) >= 60})

    # Volume bucketed by category for Recharts
    cat_totals: dict[str, float] = {}
    for t in txns:
        c = t.get("category", "other")
        cat_totals[c] = round(cat_totals.get(c, 0.0) + float(t.get("amount", 0.0)), 2)

    return {
        "metrics": {
            "total_transactions": len(txns),
            "total_volume": total_volume,
            "suspicious_transactions": len(suspicious_txns),
            "high_risk_accounts": high_risk_accounts,
            "flagged_merchants": len(flagged_merchants),
            "suspicious_lending_activity": len(suspicious_loans),
            "active_investigations": len(active_inv),
            "open_alerts": sum(1 for a in alerts if a.get("status") == "open"),
            "crypto_exit_events": len(crypto),
        },
        "volume_by_category": [{"category": k, "volume": v} for k, v in cat_totals.items()],
        "policy_thresholds": {
            "warn": settings.warn_threshold,
            "hold": settings.hold_threshold,
            "reject": settings.reject_threshold,
        },
        "db_mode": db.mode,
        "collections": db.collection_stats(),
        "simulation_banner": settings.simulation_banner,
    }


@router.get("/alerts")
def list_alerts(limit: int = 100):
    return {"alerts": db.find_many("fraud_alerts", sort_by="created_at", limit=limit)}


@router.get("/graph")
def get_fraud_graph():
    users = db.find_many("users", limit=300)
    merchants = db.find_many("merchants", limit=200)
    lenders = db.find_many("lenders", limit=100)
    pan_profiles = db.find_many("simulated_pan_profiles", limit=200)
    relationships = db.find_many("entity_relationships", limit=1000)
    crypto_txns = db.find_many("crypto_transactions", limit=300)
    alerts = db.find_many("fraud_alerts", limit=200)

    risk_map: dict[str, int] = {}
    for m in merchants:
        risk_map[m["upi_id"]] = int(m.get("risk_score", 0))
    for a in alerts:
        eid = a.get("entity_id")
        if eid:
            risk_map[eid] = max(risk_map.get(eid, 0), int(a.get("risk_score", 0)))

    G = build_fraud_graph(users, merchants, lenders, pan_profiles, relationships, crypto_txns, risk_map)
    return export_cytoscape_graph(G)


@router.get("/money-trail/{entity_id}")
def get_money_trail(entity_id: str):
    users = db.find_many("users", limit=300)
    merchants = db.find_many("merchants", limit=200)
    lenders = db.find_many("lenders", limit=100)
    pan_profiles = db.find_many("simulated_pan_profiles", limit=200)
    relationships = db.find_many("entity_relationships", limit=1000)
    crypto_txns = db.find_many("crypto_transactions", limit=300)
    alerts = db.find_many("fraud_alerts", limit=200)

    risk_map = {a["entity_id"]: int(a.get("risk_score", 0)) for a in alerts if a.get("entity_id")}
    G = build_fraud_graph(users, merchants, lenders, pan_profiles, relationships, crypto_txns, risk_map)
    return trace_money_trail(G, entity_id)


@router.get("/scam-dna")
def get_scam_dna(entity_id: str = "sharma.mart@kavach"):
    txns = db.find_many("transactions", limit=1000)
    stored = db.find_many("scam_fingerprints", limit=200)
    targets = [entity_id, "fresh.alias99@kavach", "task.rewards@kavach", "shell.layer1@kavach"]
    results = []
    seen = set()
    for t in targets:
        if t in seen:
            continue
        seen.add(t)
        res = compare_against_known_fingerprints(t, txns, stored)
        results.append(res)
    return {"templates": stored, "analyses": results}


@router.get("/drift")
def get_all_merchant_drift():
    merchants = db.find_many("merchants", limit=100)
    txns = db.find_many("transactions", limit=1000)
    return {"merchants": [analyze_merchant_drift(m, txns) for m in merchants]}


@router.get("/lifecycle")
def get_scam_lifecycle():
    txns = db.find_many("transactions", limit=1000)
    alerts = db.find_many("fraud_alerts", limit=200)
    crypto = db.find_many("crypto_transactions", limit=200)
    return detect_scam_lifecycle(txns, alerts, crypto)


@router.get("/risk/{entity_id}")
def get_entity_risk(entity_id: str):
    return compute_entity_risk_assessment(entity_id, persist=False)
