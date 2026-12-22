from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.database import db
from app.security import hash_password
from app.services.ledger_service import execute_atomic_transfer

DEMO_SCENARIOS = [
    {
        "scenario_id": "merchant_mule_account",
        "name": "Merchant Mule Account",
        "description": "Grocery merchant Sharma Fresh Mart suddenly receives loan-related inflows and rapidly forwards funds to shell & crypto accounts.",
        "target_entity": "sharma.mart@kavach",
        "risk_focus": "Merchant Drift + Money Trail + Crypto",
        "status": "idle",
    },
    {
        "scenario_id": "task_based_scam",
        "name": "Task-Based Investment Scam",
        "description": "Progressive small trust payouts escalate into large deposits routed through a mule receiver.",
        "target_entity": "task.rewards@kavach",
        "risk_focus": "Scam Lifecycle + Escalation",
        "status": "idle",
    },
    {
        "scenario_id": "predatory_digital_lending",
        "name": "Suspicious Digital Lending",
        "description": "Unregulated lender disburses far less than advertised and funnels borrower repayments to a merchant.",
        "target_entity": "quickcash.lend@kavach",
        "risk_focus": "Loan App X-Ray + Fee Discrepancy",
        "status": "idle",
    },
    {
        "scenario_id": "layered_money_movement",
        "name": "Multiple-Account Money Movement",
        "description": "Rapid multi-hop layering across synthetic accounts linked by a shared PAN identifier.",
        "target_entity": "shell.layer1@kavach",
        "risk_focus": "Cross-Domain Graph + Shared PAN",
        "status": "idle",
    },
    {
        "scenario_id": "crypto_exit_destination",
        "name": "Suspicious Crypto Destination",
        "description": "Collected funds rapidly convert into simulated transfers toward an offshore exchange wallet.",
        "target_entity": "sharma.mart@kavach",
        "risk_focus": "Crypto Intelligence + Predictive Trail",
        "status": "idle",
    },
    {
        "scenario_id": "coordinated_account_network",
        "name": "Coordinated Account Network",
        "description": "New alias UPI account mimics a known scam behavioural DNA fingerprint even after identifier change.",
        "target_entity": "fresh.alias99@kavach",
        "risk_focus": "Scam DNA Fingerprinting",
        "status": "idle",
    },
]


def _iso_hours_ago(hours: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()


def seed_database(force: bool = False) -> None:
    if not force and db.count("users") > 0:
        return

    if force:
        db.clear_all()

    pwd = hash_password("kavach123")
    now = datetime.now(timezone.utc).isoformat()

    users = [
        ("USR-ADMIN", "Aarav Mehta (Admin)", "admin@kavach.sim", "admin", "admin@kavach", 100000.0),
        ("USR-INV", "Priya Nair (Investigator)", "investigator@kavach.sim", "investigator", "investigator@kavach", 50000.0),
        ("USR-101", "Rohan Sharma", "rohan@kavach.sim", "user", "rohan@kavach", 85000.0),
        ("USR-102", "Ananya Verma", "ananya@kavach.sim", "user", "ananya@kavach", 62000.0),
        ("USR-103", "Vikram Joshi", "vikram@kavach.sim", "user", "vikram@kavach", 54000.0),
        ("USR-104", "Sneha Kulkarni", "sneha@kavach.sim", "user", "sneha@kavach", 48000.0),
        ("USR-105", "Kabir Malhotra", "kabir@kavach.sim", "user", "kabir@kavach", 75000.0),
        ("USR-106", "Meera Iyer", "meera@kavach.sim", "user", "meera@kavach", 64000.0),
        ("USR-M1", "Sharma Fresh Mart", "sharma.mart@kavach.sim", "merchant", "sharma.mart@kavach", 45000.0),
        ("USR-M2", "GreenLeaf Pharmacy", "greenleaf@kavach.sim", "merchant", "greenleaf@kavach", 92000.0),
        ("USR-L1", "TrustFin NBFC (Regulated)", "trustfin@kavach.sim", "lender", "trustfin@kavach", 2500000.0),
        ("USR-L2", "QuickCash Rapid (Unverified)", "quickcash@kavach.sim", "lender", "quickcash.lend@kavach", 1800000.0),
        ("USR-S1", "Task Rewards Hub", "task.rewards@kavach.sim", "merchant", "task.rewards@kavach", 120000.0),
        ("USR-S2", "Shell Layer 1", "shell1@kavach.sim", "user", "shell.layer1@kavach", 35000.0),
        ("USR-S3", "Shell Layer 2", "shell2@kavach.sim", "user", "shell.layer2@kavach", 25000.0),
        ("USR-S4", "Fresh Alias 99", "alias99@kavach.sim", "user", "fresh.alias99@kavach", 18000.0),
    ]

    for uid, name, email, role, upi, bal in users:
        db.insert_one(
            "users",
            {
                "user_id": uid,
                "name": name,
                "email": email,
                "password_hash": pwd,
                "role": role,
                "upi_id": upi,
                "synthetic": True,
                "created_at": now,
            },
            persist=False,
        )
        wid = f"WAL-{uid}"
        db.insert_one(
            "wallets",
            {
                "wallet_id": wid,
                "owner_id": uid,
                "owner_name": name,
                "upi_id": upi,
                "balance": bal,
                "currency": "INR",
                "status": "active",
                "updated_at": now,
            },
            persist=False,
        )
        db.insert_one(
            "accounts",
            {
                "account_id": f"ACC-{uid}",
                "owner_id": uid,
                "upi_id": upi,
                "bank_name": "KAVACH Synthetic Bank",
                "account_masked": f"XXXX-XXXX-{uid[-3:]}",
                "status": "active",
            },
            persist=False,
        )

    # Merchants with normal baselines
    db.insert_one(
        "merchants",
        {
            "merchant_id": "MCH-001",
            "owner_id": "USR-M1",
            "name": "Sharma Fresh Mart",
            "upi_id": "sharma.mart@kavach",
            "category": "grocery_retail",
            "verified": True,
            "baseline": {
                "avg_txn_value": 420.0,
                "avg_daily_volume": 5500.0,
                "avg_unique_senders": 8,
                "typical_hours": [8, 21],
                "out_to_in_ratio": 0.15,
            },
            "drift_score": 0,
            "risk_score": 8,
            "created_at": _iso_hours_ago(720),
        },
        persist=False,
    )
    db.insert_one(
        "merchants",
        {
            "merchant_id": "MCH-002",
            "owner_id": "USR-M2",
            "name": "GreenLeaf Pharmacy",
            "upi_id": "greenleaf@kavach",
            "category": "pharmacy",
            "verified": True,
            "baseline": {
                "avg_txn_value": 680.0,
                "avg_daily_volume": 9000.0,
                "avg_unique_senders": 10,
                "typical_hours": [8, 22],
                "out_to_in_ratio": 0.2,
            },
            "drift_score": 0,
            "risk_score": 5,
            "created_at": _iso_hours_ago(720),
        },
        persist=False,
    )
    db.insert_one(
        "merchants",
        {
            "merchant_id": "MCH-003",
            "owner_id": "USR-S1",
            "name": "Task Rewards Hub",
            "upi_id": "task.rewards@kavach",
            "category": "online_services",
            "verified": False,
            "baseline": {
                "avg_txn_value": 500.0,
                "avg_daily_volume": 4000.0,
                "avg_unique_senders": 5,
                "typical_hours": [9, 20],
                "out_to_in_ratio": 0.25,
            },
            "drift_score": 0,
            "risk_score": 25,
            "created_at": _iso_hours_ago(240),
        },
        persist=False,
    )

    # Synthetic PAN profiles
    db.insert_one(
        "simulated_pan_profiles",
        {
            "pan_id": "SYNPAN-001X",
            "holder_label": "Synthetic Cluster A",
            "linked_upis": ["sharma.mart@kavach", "shell.layer1@kavach"],
            "risk_flag": "shared_device_and_pan_sim",
        },
        persist=False,
    )
    db.insert_one(
        "simulated_pan_profiles",
        {
            "pan_id": "SYNPAN-002Y",
            "holder_label": "Synthetic Cluster B",
            "linked_upis": ["shell.layer1@kavach", "shell.layer2@kavach", "fresh.alias99@kavach"],
            "risk_flag": "rapid_onboarding_cluster",
        },
        persist=False,
    )

    # Borrowers
    for bid, uid, name, email, income, pan in [
        ("BRW-001", "USR-101", "Rohan Sharma", "rohan@kavach.sim", 55000.0, "SYNPAN-B101"),
        ("BRW-002", "USR-102", "Ananya Verma", "ananya@kavach.sim", 42000.0, "SYNPAN-B102"),
        ("BRW-003", "USR-103", "Vikram Joshi", "vikram@kavach.sim", 38000.0, "SYNPAN-B103"),
    ]:
        db.insert_one(
            "borrowers",
            {
                "borrower_id": bid,
                "user_id": uid,
                "name": name,
                "email": email,
                "monthly_income": income,
                "pan_id": pan,
                "created_at": _iso_hours_ago(300),
            },
            persist=False,
        )

    # Lenders
    db.insert_one(
        "lenders",
        {
            "lender_id": "LND-001",
            "name": "TrustFin NBFC (Regulated)",
            "upi_id": "trustfin@kavach",
            "regulated_entity": True,
            "rbi_reg_synthetic": "SYN-NBFC-2024-0091",
            "advertised_apr": 16.5,
            "processing_fee_pct": 2.0,
            "kfs_disclosed": True,
            "privacy_policy_url": "https://sim.kavach.local/trustfin/privacy",
            "disclosed_permissions": ["CAMERA_KYC", "NOTIFICATIONS"],
            "repayment_clarity_score": 92,
            "created_at": _iso_hours_ago(900),
        },
        persist=False,
    )
    db.insert_one(
        "lenders",
        {
            "lender_id": "LND-002",
            "name": "QuickCash Rapid (Unverified)",
            "upi_id": "quickcash.lend@kavach",
            "regulated_entity": False,
            "rbi_reg_synthetic": None,
            "advertised_apr": 24.0,
            "processing_fee_pct": 24.0,
            "kfs_disclosed": False,
            "privacy_policy_url": "",
            "disclosed_permissions": [
                "READ_CONTACTS",
                "READ_SMS",
                "READ_CALL_LOG",
                "ACCESS_FINE_LOCATION",
                "READ_EXTERNAL_STORAGE",
            ],
            "repayment_clarity_score": 28,
            "created_at": _iso_hours_ago(200),
        },
        persist=False,
    )

    # Seed Loans
    db.insert_one(
        "loans",
        {
            "loan_id": "LN-1001",
            "borrower_id": "BRW-001",
            "lender_id": "LND-001",
            "lender_name": "TrustFin NBFC (Regulated)",
            "advertised_amount": 50000.0,
            "disbursed_amount": 49000.0,
            "processing_fee": 1000.0,
            "disbursement_gap_pct": 2.0,
            "advertised_apr": 16.5,
            "effective_apr": 24.6,
            "tenure_days": 180,
            "kfs_disclosed": True,
            "repaid_amount": 10000.0,
            "status": "disbursed",
            "purpose": "Home electronics",
            "created_at": _iso_hours_ago(160),
        },
        persist=False,
    )
    db.insert_one(
        "loans",
        {
            "loan_id": "LN-1002",
            "borrower_id": "BRW-002",
            "lender_id": "LND-002",
            "lender_name": "QuickCash Rapid (Unverified)",
            "advertised_amount": 40000.0,
            "disbursed_amount": 28000.0,
            "processing_fee": 12000.0,
            "disbursement_gap_pct": 30.0,
            "advertised_apr": 24.0,
            "effective_apr": 556.0,
            "tenure_days": 30,
            "kfs_disclosed": False,
            "repaid_amount": 0.0,
            "status": "disbursed",
            "purpose": "Emergency cash",
            "created_at": _iso_hours_ago(48),
        },
        persist=False,
    )

    # Known Scam DNA behavioural fingerprint templates (for matching new alias accounts)
    db.insert_one(
        "scam_fingerprints",
        {
            "fingerprint_id": "DNA-MULE-TEMPLATE",
            "entity_id": "historical.mule.case07@kavach",
            "pattern_label": "Rapid Loan-to-Merchant Pass-Through Mule",
            "vector": [0.75, 0.80, 0.88, 0.45, 0.65, 0.40, 0.78, 0.82],
            "notes": "Synthetic template derived from historical simulated mule-merchant case.",
        },
        persist=False,
    )
    db.insert_one(
        "scam_fingerprints",
        {
            "fingerprint_id": "DNA-TASK-TEMPLATE",
            "entity_id": "historical.task.case03@kavach",
            "pattern_label": "Escalating Task-Based Investment Pattern",
            "vector": [0.60, 0.72, 0.65, 0.30, 0.55, 0.35, 0.90, 0.35],
            "notes": "Small initial trust payments followed by sharp escalation.",
        },
        persist=False,
    )

    # Normal baseline retail transactions for Sharma Fresh Mart & GreenLeaf Pharmacy
    baseline_txns = [
        ("rohan@kavach", "sharma.mart@kavach", 380.0, "Groceries", "MCH-001", 72),
        ("ananya@kavach", "sharma.mart@kavach", 510.0, "Daily vegetables", "MCH-001", 60),
        ("vikram@kavach", "sharma.mart@kavach", 295.0, "Milk & bread", "MCH-001", 50),
        ("sneha@kavach", "sharma.mart@kavach", 460.0, "Monthly staples", "MCH-001", 36),
        ("kabir@kavach", "sharma.mart@kavach", 425.0, "Kitchen supplies", "MCH-001", 28),
        ("meera@kavach", "sharma.mart@kavach", 350.0, "Fresh fruits", "MCH-001", 24),
        ("rohan@kavach", "greenleaf@kavach", 720.0, "Medicines", "MCH-002", 48),
        ("ananya@kavach", "greenleaf@kavach", 540.0, "Pharmacy order", "MCH-002", 30),
        ("kabir@kavach", "greenleaf@kavach", 810.0, "Wellness kit", "MCH-002", 18),
    ]
    for i, (src, dst, amt, note, mid, hrs_ago) in enumerate(baseline_txns):
        execute_atomic_transfer(
            src,
            dst,
            amt,
            f"SEED-BASE-{i:03d}",
            category="retail_purchase",
            note=note,
            merchant_id=mid,
            timestamp=_iso_hours_ago(hrs_ago),
        )

    # Seed simulation scenario definitions
    for sc in DEMO_SCENARIOS:
        db.insert_one("simulation_scenarios", sc, persist=False)

    db.flush()
