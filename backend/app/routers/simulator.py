from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.database import db
from app.services.simulator_service import SIM_STATE, pause_simulator, reset_simulator, run_scenario

router = APIRouter(prefix="/api/simulator", tags=["Scam Lifecycle Simulator"])


@router.get("/scenarios")
def list_scenarios():
    return {
        "state": dict(SIM_STATE),
        "scenarios": db.find_many("simulation_scenarios", limit=50),
    }


@router.post("/{scenario_id}/start")
def start_scenario(scenario_id: str):
    res = run_scenario(scenario_id)
    if "error" in res:
        raise HTTPException(status_code=404, detail=res["error"])
    return res


@router.post("/pause")
def pause():
    return pause_simulator()


@router.post("/reset")
def reset():
    return reset_simulator()


@router.post("/replay")
def replay():
    scenario_id = SIM_STATE.get("active_scenario") or "merchant_mule_account"
    reset_simulator()
    return run_scenario(scenario_id)


@router.post("/demo")
def one_click_hackathon_demo():
    """Resets to clean baseline and runs the flagship end-to-end Merchant Mule + Crypto demo."""
    reset_simulator()
    return run_scenario("merchant_mule_account")
