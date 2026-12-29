from __future__ import annotations

import os
from pathlib import Path
from pydantic import BaseModel


class Settings(BaseModel):
    app_name: str = "KAVACH Fraud Intelligence API"
    version: str = "1.0.0"
    simulation_banner: str = (
        "SIMULATION ENVIRONMENT: All identities, PAN profiles, balances, loans, "
        "crypto destinations, and transactions are synthetic."
    )
    mongodb_url: str | None = os.getenv("MONGODB_URL")
    mongodb_db: str = os.getenv("MONGODB_DB", "kavach_sim")
    local_store_path: str = os.getenv(
        "LOCAL_STORE_PATH",
        str(Path(__file__).resolve().parent.parent / "data" / "kavach_store.json"),
    )
    jwt_secret: str = os.getenv("JWT_SECRET", "kavach-sim-dev-secret-key-2026-hs256")
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))

    # Configurable Pre-Payment Risk Policy thresholds (0-100)
    warn_threshold: int = int(os.getenv("RISK_POLICY_WARN_THRESHOLD", "45"))
    hold_threshold: int = int(os.getenv("RISK_POLICY_HOLD_THRESHOLD", "75"))
    reject_threshold: int = int(os.getenv("RISK_POLICY_REJECT_THRESHOLD", "92"))

    # Risk score weights (sum = 1.0)
    weight_txn_anomaly: float = 0.22
    weight_merchant_drift: float = 0.20
    weight_scam_dna: float = 0.16
    weight_graph_risk: float = 0.18
    weight_loan_risk: float = 0.12
    weight_crypto_risk: float = 0.08
    weight_feedback_adj: float = 0.04


settings = Settings()
