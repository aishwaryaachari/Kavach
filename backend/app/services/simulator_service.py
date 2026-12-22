from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from app.agents.orchestrator import run_multi_agent_investigation
from app.database import db
from app.services.ledger_service import execute_atomic_transfer
from app.services.seed_service import seed_database
from app.services.ws_manager import ws_manager

SIM_STATE: dict[str, Any] = {
    "active_scenario": None,
    "status": "idle",
    "events_generated": 0,
    "last_run_at": None,
    "last_investigation_id": None,
}


def _now_offset(minutes_ago: int = 0) -> str:
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat()


def _emit_txn(
    src: str,
    dst: str,
    amount: float,
    key_prefix: str,
    *,
    category: str,
    note: str,
    merchant_id: str | None = None,
    loan_id: str | None = None,
    risk_score: int = 0,
    risk_category: str = "Low Risk",
    reasons: list[str] | None = None,
    ts: str | None = None,
) -> dict[str, Any]:
    txn, _ = execute_atomic_transfer(
        src,
        dst,
        amount,
        f"{key_prefix}-{secrets.token_hex(3)}",
        category=category,
        note=note,
        merchant_id=merchant_id,
        loan_id=loan_id,
        risk_score=risk_score,
        risk_category=risk_category,
        detection_reasons=reasons or [],
        timestamp=ts or _now_offset(0),
        skip_balance_check=True,
    )
    SIM_STATE["events_generated"] += 1
    ws_manager.broadcast_sync("transaction", txn)
    return txn


def run_scenario(scenario_id: str) -> dict[str, Any]:
    scenario = db.find_one("simulation_scenarios", {"scenario_id": scenario_id})
    if not scenario:
        return {"error": f"Unknown scenario '{scenario_id}'"}

    SIM_STATE["active_scenario"] = scenario_id
    SIM_STATE["status"] = "running"
    SIM_STATE["last_run_at"] = _now_offset(0)
    db.update_one("simulation_scenarios", {"scenario_id": scenario_id}, {"$set": {"status": "running"}})

    generated: list[dict[str, Any]] = []
    target_entity = scenario["target_entity"]

    if scenario_id in {"merchant_mule_account", "crypto_exit_destination"}:
        # Sudden burst of loan-related transfers to Sharma Fresh Mart (normal grocery baseline = ₹420)
        burst = [
            ("quickcash.lend@kavach", "sharma.mart@kavach", 18500.0, "Loan settlement batch #1"),
            ("ananya@kavach", "sharma.mart@kavach", 14000.0, "Loan repayment redirect"),
            ("vikram@kavach", "sharma.mart@kavach", 16200.0, "Loan-linked transfer"),
            ("sneha@kavach", "sharma.mart@kavach", 12800.0, "Rapid loan disbursement hop"),
            ("kabir@kavach", "sharma.mart@kavach", 19500.0, "Late-night loan transfer"),
        ]
        for idx, (src, dst, amt, note) in enumerate(burst):
            generated.append(
                _emit_txn(
                    src,
                    dst,
                    amt,
                    f"SIM-MULE-{idx}",
                    category="loan_related",
                    note=note,
                    merchant_id="MCH-001",
                    loan_id="LN-1002",
                    risk_score=72 + idx * 3,
                    risk_category="High Risk",
                    reasons=["Loan-related inflow inconsistent with grocery baseline", "Sudden amount spike >30x baseline"],
                    ts=_now_offset(20 - idx * 3),
                )
            )
        # Rapid outgoing layering to shell accounts
        generated.append(
            _emit_txn(
                "sharma.mart@kavach",
                "shell.layer1@kavach",
                48000.0,
                "SIM-OUT-1",
                category="mule_hop",
                note="Rapid outgoing pass-through",
                risk_score=86,
                risk_category="Critical Risk",
                reasons=["High out/in pass-through ratio", "Linked via shared synthetic PAN cluster"],
                ts=_now_offset(4),
            )
        )
        generated.append(
            _emit_txn(
                "shell.layer1@kavach",
                "shell.layer2@kavach",
                42000.0,
                "SIM-OUT-2",
                category="mule_hop",
                note="Layer 2 mule transfer",
                risk_score=88,
                risk_category="Critical Risk",
                reasons=["Sequential multi-hop layering"],
                ts=_now_offset(2),
            )
        )
        # Simulated crypto exit
        ctx = {
            "crypto_txn_id": f"CRX-{secrets.token_hex(4).upper()}",
            "source_upi": "shell.layer2@kavach",
            "source_account_id": "ACC-USR-S3",
            "destination_exchange": "SIM-OFFSHORE-EXCH-09",
            "destination_wallet": f"0xSIM{secrets.token_hex(6)}",
            "amount": 39500.0,
            "asset": "USDT-SIM",
            "risk_flag": "high_risk_offshore_exit_sim",
            "timestamp": _now_offset(1),
            "synthetic": True,
        }
        db.insert_one("crypto_transactions", ctx)
        ws_manager.broadcast_sync("crypto_event", ctx)
        target_entity = "sharma.mart@kavach"

    elif scenario_id == "task_based_scam":
        ladder = [
            ("task.rewards@kavach", "rohan@kavach", 300.0, "Stage 2: Initial trust reward"),
            ("rohan@kavach", "task.rewards@kavach", 1500.0, "Stage 3: VIP task unlock"),
            ("rohan@kavach", "task.rewards@kavach", 4800.0, "Stage 3: Escalated task deposit"),
            ("rohan@kavach", "task.rewards@kavach", 14500.0, "Stage 4: Large tier deposit"),
            ("task.rewards@kavach", "shell.layer1@kavach", 19000.0, "Stage 5: Rapid fund layering"),
        ]
        for idx, (src, dst, amt, note) in enumerate(ladder):
            generated.append(
                _emit_txn(
                    src,
                    dst,
                    amt,
                    f"SIM-TASK-{idx}",
                    category="task_scam",
                    note=note,
                    merchant_id="MCH-003",
                    risk_score=40 + idx * 11,
                    risk_category="High Risk" if idx >= 2 else "Medium Risk",
                    reasons=["Task-based scam amount escalation pattern"],
                    ts=_now_offset(30 - idx * 5),
                )
            )
        target_entity = "task.rewards@kavach"

    elif scenario_id == "predatory_digital_lending":
        generated.append(
            _emit_txn(
                "quickcash.lend@kavach",
                "ananya@kavach",
                28000.0,
                "SIM-LOAN-DISB",
                category="loan_related",
                note="Disbursed ₹28,000 vs ₹40,000 advertised (30% fee gap)",
                loan_id="LN-1002",
                risk_score=74,
                risk_category="High Risk",
                reasons=["Disbursed vs advertised discrepancy >= 25%", "Missing Key Fact Statement (KFS)"],
            )
        )
        generated.append(
            _emit_txn(
                "ananya@kavach",
                "sharma.mart@kavach",
                14000.0,
                "SIM-LOAN-MCH",
                category="loan_related",
                note="Suspicious loan repayment routed to grocery merchant",
                loan_id="LN-1002",
                merchant_id="MCH-001",
                risk_score=80,
                risk_category="Critical Risk",
                reasons=["Borrower-to-merchant loan payment anomaly"],
            )
        )
        target_entity = "quickcash.lend@kavach"

    elif scenario_id == "layered_money_movement":
        hops = [
            ("kabir@kavach", "shell.layer1@kavach", 26000.0),
            ("shell.layer1@kavach", "shell.layer2@kavach", 25200.0),
            ("shell.layer2@kavach", "fresh.alias99@kavach", 24500.0),
        ]
        for idx, (src, dst, amt) in enumerate(hops):
            generated.append(
                _emit_txn(
                    src,
                    dst,
                    amt,
                    f"SIM-HOP-{idx}",
                    category="mule_hop",
                    note=f"Layered hop #{idx + 1}",
                    risk_score=70 + idx * 7,
                    risk_category="High Risk",
                    reasons=["Rapid multi-hop forwarding across shared PAN cluster"],
                    ts=_now_offset(6 - idx * 2),
                )
            )
        target_entity = "shell.layer1@kavach"

    elif scenario_id == "coordinated_account_network":
        alias_txns = [
            ("rohan@kavach", "fresh.alias99@kavach", 12000.0),
            ("meera@kavach", "fresh.alias99@kavach", 15500.0),
            ("vikram@kavach", "fresh.alias99@kavach", 14200.0),
            ("fresh.alias99@kavach", "shell.layer2@kavach", 38000.0),
        ]
        for idx, (src, dst, amt) in enumerate(alias_txns):
            generated.append(
                _emit_txn(
                    src,
                    dst,
                    amt,
                    f"SIM-DNA-{idx}",
                    category="loan_related" if idx < 3 else "mule_hop",
                    note="Alias identifier behavioural match test",
                    risk_score=68 + idx * 5,
                    risk_category="High Risk",
                    reasons=["Behavioural DNA matches known mule template despite new UPI ID"],
                )
            )
        target_entity = "fresh.alias99@kavach"

    # Trigger full 9-agent investigation
    investigation = run_multi_agent_investigation(target_entity, trigger=f"simulator:{scenario_id}")
    SIM_STATE["status"] = "completed"
    SIM_STATE["last_investigation_id"] = investigation["investigation_id"]
    db.update_one("simulation_scenarios", {"scenario_id": scenario_id}, {"$set": {"status": "completed"}})

    ws_manager.broadcast_sync(
        "simulator_update",
        {
            "scenario_id": scenario_id,
            "status": "completed",
            "events_generated": len(generated),
            "investigation_id": investigation["investigation_id"],
            "risk_score": investigation["risk_score"],
        },
    )

    return {
        "scenario_id": scenario_id,
        "target_entity": target_entity,
        "events_generated": len(generated),
        "transactions": generated,
        "investigation": investigation,
    }


def pause_simulator() -> dict[str, Any]:
    SIM_STATE["status"] = "paused"
    ws_manager.broadcast_sync("simulator_update", {"status": "paused"})
    return dict(SIM_STATE)


def reset_simulator() -> dict[str, Any]:
    seed_database(force=True)
    SIM_STATE.update(
        {
            "active_scenario": None,
            "status": "idle",
            "events_generated": 0,
            "last_run_at": None,
            "last_investigation_id": None,
        }
    )
    ws_manager.broadcast_sync("simulator_update", {"status": "reset"})
    return dict(SIM_STATE)
