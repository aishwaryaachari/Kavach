from __future__ import annotations

from fastapi import APIRouter

from app.agents.orchestrator import AGENT_REGISTRY, run_multi_agent_investigation
from app.database import db

router = APIRouter(prefix="/api/agents", tags=["Multi-Agent AI"])


@router.get("/status")
def agents_status():
    latest_invs = db.find_many("ai_investigations", sort_by="created_at", limit=5)
    latest_findings_by_agent: dict[str, dict] = {}
    if latest_invs:
        for f in latest_invs[0].get("agent_findings", []):
            latest_findings_by_agent[f["agent_id"]] = f

    agents = []
    for a in AGENT_REGISTRY:
        lf = latest_findings_by_agent.get(a["agent_id"])
        agents.append(
            {
                **a,
                "status": "completed" if lf else "standby",
                "latest_score": lf.get("score") if lf else None,
                "latest_summary": lf.get("summary") if lf else "Awaiting next investigation trigger.",
                "latest_entity": lf.get("entity_id") if lf else None,
                "latest_timestamp": lf.get("timestamp") if lf else None,
            }
        )
    return {
        "orchestrator": latest_invs[0].get("orchestrator") if latest_invs else "kavach_state_graph_v1",
        "total_investigations": db.count("ai_investigations"),
        "agents": agents,
        "latest_investigation": latest_invs[0] if latest_invs else None,
    }


@router.post("/investigate/{entity_id}")
def trigger_investigation(entity_id: str):
    return run_multi_agent_investigation(entity_id, trigger="api_manual")
