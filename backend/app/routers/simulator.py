from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.database import db
from app.services.emergency_service import get_active_emergency
from app.services.simulator_service import SIM_STATE, pause_simulator, reset_simulator, run_scenario

router = APIRouter(prefix="/api/simulator", tags=["Scam Lifecycle Simulator"])


@router.get("/scenarios")
def list_scenarios():
    return {
        "state": dict(SIM_STATE),
        "scenarios": db.find_many("simulation_scenarios", limit=50),
    }


def _assert_not_paused() -> None:
    active = get_active_emergency(scope="global")
    if active:
        raise HTTPException(
            status_code=423,
            detail={
                "message": "Global Emergency Protection Mode is active: simulated outgoing payments are paused.",
                "session_id": active["session_id"],
                "expires_at": active["expires_at"],
            },
        )


@router.post("/{scenario_id}/start")
def start_scenario(scenario_id: str):
    _assert_not_paused()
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
    _assert_not_paused()
    scenario_id = SIM_STATE.get("active_scenario") or "merchant_mule_account"
    reset_simulator()
    return run_scenario(scenario_id)


@router.post("/demo")
def one_click_hackathon_demo():
    """Resets to clean baseline and runs the flagship end-to-end Merchant Mule + Crypto demo."""
    reset_simulator()
    return run_scenario("merchant_mule_account")
