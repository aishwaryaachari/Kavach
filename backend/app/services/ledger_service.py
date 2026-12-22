from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status

from app.database import db
from app.security import record_audit_log


def execute_atomic_transfer(
    sender_upi: str,
    receiver_upi: str,
    amount: float,
    idempotency_key: str,
    *,
    txn_status: str = "completed",
    category: str = "peer_transfer",
    note: str = "",
    merchant_id: str | None = None,
    loan_id: str | None = None,
    risk_score: int = 0,
    risk_category: str = "Low Risk",
    detection_reasons: list[str] | None = None,
    policy_action: str = "allow",
    actor_id: str = "system",
    actor_role: str = "system",
    timestamp: str | None = None,
    skip_balance_check: bool = False,
) -> tuple[dict[str, Any], bool]:
    """
    Executes an atomic, idempotent simulated wallet transfer with double-entry ledger entries.
    Returns (transaction_doc, was_duplicate).
    """
    if amount <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Amount must be positive")
    if sender_upi == receiver_upi:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Sender and receiver cannot be identical")

    ts = timestamp or datetime.now(timezone.utc).isoformat()

    with db.lock():
        existing = db.find_one("transactions", {"idempotency_key": idempotency_key})
        if existing:
            return existing, True

        sender_wallet = db.find_one("wallets", {"upi_id": sender_upi})
        receiver_wallet = db.find_one("wallets", {"upi_id": receiver_upi})

        if not sender_wallet:
            raise HTTPException(status_code=404, detail=f"Sender wallet '{sender_upi}' not found")
        if not receiver_wallet:
            raise HTTPException(status_code=404, detail=f"Receiver wallet '{receiver_upi}' not found")

        should_settle = txn_status == "completed"
        if should_settle and not skip_balance_check and float(sender_wallet.get("balance", 0.0)) < amount:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient simulated balance (available: ₹{sender_wallet['balance']:.2f})",
            )

        txn_id = f"TXN-{secrets.token_hex(4).upper()}"
        txn_doc: dict[str, Any] = {
            "txn_id": txn_id,
            "idempotency_key": idempotency_key,
            "sender_upi": sender_upi,
            "receiver_upi": receiver_upi,
            "sender_id": sender_wallet.get("owner_id"),
            "receiver_id": receiver_wallet.get("owner_id"),
            "amount": round(float(amount), 2),
            "category": category,
            "note": note,
            "merchant_id": merchant_id,
            "loan_id": loan_id,
            "status": txn_status,
            "risk_score": int(risk_score),
            "risk_category": risk_category,
            "policy_action": policy_action,
            "detection_reasons": detection_reasons or [],
            "timestamp": ts,
            "synthetic": True,
        }

        if should_settle:
            sender_before = round(float(sender_wallet["balance"]), 2)
            sender_after = round(sender_before - amount, 2)
            receiver_before = round(float(receiver_wallet["balance"]), 2)
            receiver_after = round(receiver_before + amount, 2)

            db.update_one(
                "wallets",
                {"wallet_id": sender_wallet["wallet_id"]},
                {"$set": {"balance": sender_after, "updated_at": ts}},
            )
            db.update_one(
                "wallets",
                {"wallet_id": receiver_wallet["wallet_id"]},
                {"$set": {"balance": receiver_after, "updated_at": ts}},
            )

            db.insert_one(
                "ledger_entries",
                {
                    "entry_id": f"LED-{secrets.token_hex(4).upper()}",
                    "txn_id": txn_id,
                    "wallet_id": sender_wallet["wallet_id"],
                    "upi_id": sender_upi,
                    "entry_type": "DEBIT",
                    "amount": round(float(amount), 2),
                    "balance_before": sender_before,
                    "balance_after": sender_after,
                    "counterparty_upi": receiver_upi,
                    "timestamp": ts,
                },
            )
            db.insert_one(
                "ledger_entries",
                {
                    "entry_id": f"LED-{secrets.token_hex(4).upper()}",
                    "txn_id": txn_id,
                    "wallet_id": receiver_wallet["wallet_id"],
                    "upi_id": receiver_upi,
                    "entry_type": "CREDIT",
                    "amount": round(float(amount), 2),
                    "balance_before": receiver_before,
                    "balance_after": receiver_after,
                    "counterparty_upi": sender_upi,
                    "timestamp": ts,
                },
            )

        db.insert_one("transactions", txn_doc)

        # Record cross-domain graph edge
        rel_type = "sent_loan_payment_to" if loan_id else "sent_payment_to"
        db.insert_one(
            "entity_relationships",
            {
                "rel_id": f"REL-{secrets.token_hex(4).upper()}",
                "source_id": sender_upi,
                "target_id": receiver_upi,
                "relationship_type": rel_type,
                "amount": round(float(amount), 2),
                "txn_id": txn_id,
                "evidence_source": "transaction_ledger",
                "confidence": 1.0,
                "investigation_status": "observed",
                "timestamp": ts,
            },
        )

        record_audit_log(
            actor_id=actor_id,
            actor_role=actor_role,
            action=f"transaction_{txn_status}",
            target_type="transaction",
            target_id=txn_id,
            details={
                "sender_upi": sender_upi,
                "receiver_upi": receiver_upi,
                "amount": txn_doc["amount"],
                "risk_score": txn_doc["risk_score"],
                "policy_action": policy_action,
            },
        )
        return txn_doc, False
