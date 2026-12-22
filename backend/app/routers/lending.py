from __future__ import annotations

import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app.database import db
from app.models.schemas import (
    BorrowerCreateRequest,
    LenderCreateRequest,
    LoanApplyRequest,
    LoanRepayRequest,
    LoanXRayRequest,
)
from app.services.ledger_service import execute_atomic_transfer
from app.services.lending_service import calculate_effective_apr, run_loan_app_xray
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/lending", tags=["Digital Lending Platform"])


@router.get("/borrowers")
def list_borrowers():
    return {"borrowers": db.find_many("borrowers", limit=200)}


@router.post("/borrowers")
def create_borrower(req: BorrowerCreateRequest):
    bid = f"BRW-{secrets.token_hex(3).upper()}"
    doc = {
        "borrower_id": bid,
        "name": req.name,
        "email": req.email,
        "phone_synthetic": req.phone_synthetic,
        "monthly_income": req.monthly_income,
        "pan_id": req.pan_id or f"SYNPAN-{secrets.token_hex(2).upper()}",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    db.insert_one("borrowers", doc)
    return doc


@router.get("/lenders")
def list_lenders():
    return {"lenders": db.find_many("lenders", limit=100)}


@router.post("/lenders")
def create_lender(req: LenderCreateRequest):
    lid = f"LND-{secrets.token_hex(3).upper()}"
    upi = f"{req.name.lower().split()[0]}.{lid.lower()}@kavach"
    now = datetime.now(timezone.utc).isoformat()
    doc = {
        "lender_id": lid,
        "upi_id": upi,
        **req.model_dump(),
        "created_at": now,
    }
    db.insert_one("lenders", doc)
    db.insert_one(
        "wallets",
        {
            "wallet_id": f"WAL-{lid}",
            "owner_id": lid,
            "owner_name": req.name,
            "upi_id": upi,
            "balance": 1_000_000.0,
            "currency": "INR",
            "status": "active",
            "updated_at": now,
        },
    )
    return doc


@router.get("/loans")
def list_loans():
    return {"loans": db.find_many("loans", sort_by="created_at", limit=300)}


@router.post("/loans/apply")
def apply_loan(req: LoanApplyRequest):
    borrower = db.find_one("borrowers", {"borrower_id": req.borrower_id})
    lender = db.find_one("lenders", {"lender_id": req.lender_id})
    if not borrower:
        raise HTTPException(status_code=404, detail="Borrower not found")
    if not lender:
        raise HTTPException(status_code=404, detail="Lender not found")

    fee_pct = float(lender.get("processing_fee_pct", 2.0))
    fee = round(req.advertised_amount * (fee_pct / 100.0), 2)
    disbursed = round(req.advertised_amount - fee, 2)
    eff_apr = calculate_effective_apr(
        req.advertised_amount,
        disbursed,
        fee,
        float(lender.get("advertised_apr", 18.0)),
        req.tenure_days,
    )

    loan_id = f"LN-{secrets.token_hex(3).upper()}"
    doc = {
        "loan_id": loan_id,
        "borrower_id": borrower["borrower_id"],
        "borrower_name": borrower["name"],
        "lender_id": lender["lender_id"],
        "lender_name": lender["name"],
        "advertised_amount": req.advertised_amount,
        "disbursed_amount": disbursed,
        "processing_fee": fee,
        "disbursement_gap_pct": round(fee_pct, 1),
        "advertised_apr": float(lender.get("advertised_apr", 18.0)),
        "effective_apr": eff_apr,
        "tenure_days": req.tenure_days,
        "kfs_disclosed": bool(lender.get("kfs_disclosed", False)),
        "repaid_amount": 0.0,
        "status": "applied",
        "purpose": req.purpose,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    db.insert_one("loans", doc)
    return doc


@router.post("/loans/{loan_id}/approve")
def approve_loan(loan_id: str):
    loan = db.find_one("loans", {"loan_id": loan_id})
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
    db.update_one("loans", {"loan_id": loan_id}, {"$set": {"status": "approved"}})
    return {**loan, "status": "approved"}


ALIAS_PREFIXES = ["quickpay", "fastsettle", "storehub", "martpay", "easypay", "cashlink", "rapidhub"]


def _create_rotating_alias_wallet(purpose: str = "repayment", loan_id: str | None = None) -> dict:
    """Creates a brand-new rotating synthetic UPI alias linked to the QuickCash cluster."""
    prefix = ALIAS_PREFIXES[secrets.randbelow(len(ALIAS_PREFIXES))]
    suffix = secrets.token_hex(2)
    upi_id = f"{prefix}.{suffix}@kavach"
    uid = f"USR-AL-{secrets.token_hex(3).upper()}"
    now = datetime.now(timezone.utc).isoformat()
    display_name = f"{prefix.title()} {suffix.upper()}"

    db.insert_one(
        "users",
        {
            "user_id": uid,
            "name": display_name,
            "email": f"{prefix}.{suffix}@kavach.sim",
            "password_hash": "",
            "role": "merchant",
            "upi_id": upi_id,
            "synthetic": True,
            "created_at": now,
        },
    )
    db.insert_one(
        "wallets",
        {
            "wallet_id": f"WAL-{uid}",
            "owner_id": uid,
            "owner_name": display_name,
            "upi_id": upi_id,
            "balance": 500_000.0 if purpose == "disbursement" else 0.0,
            "currency": "INR",
            "status": "active",
            "updated_at": now,
        },
    )
    # Link alias to QuickCash / Sharma mule cluster so KAVACH detects behaviour across identifier changes
    db.insert_one(
        "entity_relationships",
        {
            "rel_id": f"REL-{secrets.token_hex(4).upper()}",
            "source_id": "quickcash.lend@kavach",
            "target_id": upi_id,
            "relationship_type": "shared_identifier_with",
            "evidence_source": "rotating_alias_sim",
            "confidence": 0.91,
            "investigation_status": "inferred",
            "timestamp": now,
        },
    )
    return {"upi_id": upi_id, "name": display_name, "loan_id": loan_id, "purpose": purpose}


@router.post("/generate-alias-upi")
def generate_alias_upi(payload: dict | None = None):
    data = payload or {}
    return _create_rotating_alias_wallet(
        purpose=str(data.get("purpose", "repayment")),
        loan_id=data.get("loan_id"),
    )


@router.post("/loans/{loan_id}/disburse")
async def disburse_loan(loan_id: str):
    loan = db.find_one("loans", {"loan_id": loan_id})
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
    lender = db.find_one("lenders", {"lender_id": loan["lender_id"]})
    borrower = db.find_one("borrowers", {"borrower_id": loan["borrower_id"]})
    user = db.find_one("users", {"user_id": borrower.get("user_id")}) if borrower else None
    is_regulated = bool((lender or {}).get("regulated_entity", False))
    if is_regulated:
        src_upi = (lender or {}).get("upi_id", "trustfin@kavach")
    else:
        alias = _create_rotating_alias_wallet(purpose="disbursement", loan_id=loan_id)
        src_upi = alias["upi_id"]
    dst_upi = (user or {}).get("upi_id", "rohan@kavach")

    txn, _ = execute_atomic_transfer(
        src_upi,
        dst_upi,
        float(loan["disbursed_amount"]),
        f"DISB-{loan_id}",
        category="loan_related",
        note=f"Loan disbursement {loan_id} (advertised ₹{loan['advertised_amount']:,.0f})",
        loan_id=loan_id,
        risk_score=62 if float(loan.get("disbursement_gap_pct", 0)) >= 15 else 10,
        risk_category="High Risk" if float(loan.get("disbursement_gap_pct", 0)) >= 15 else "Low Risk",
        skip_balance_check=True,
    )
    db.update_one("loans", {"loan_id": loan_id}, {"$set": {"status": "disbursed", "disbursed_from_upi": src_upi}})
    await ws_manager.broadcast("transaction", txn)
    return {"loan": {**loan, "status": "disbursed", "disbursed_from_upi": src_upi}, "transaction": txn}


@router.post("/loans/{loan_id}/repay")
async def repay_loan(loan_id: str, req: LoanRepayRequest):
    loan = db.find_one("loans", {"loan_id": loan_id})
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found")
    borrower = db.find_one("borrowers", {"borrower_id": loan["borrower_id"]})
    user = db.find_one("users", {"user_id": borrower.get("user_id")}) if borrower else None
    lender = db.find_one("lenders", {"lender_id": loan["lender_id"]})
    src_upi = (user or {}).get("upi_id", "rohan@kavach")
    dst_upi = req.destination_upi or (lender or {}).get("upi_id", "trustfin@kavach")
    merchant = db.find_one("merchants", {"upi_id": dst_upi})

    txn, _ = execute_atomic_transfer(
        src_upi,
        dst_upi,
        req.amount,
        f"REPAY-{loan_id}-{secrets.token_hex(3)}",
        category="loan_related",
        note=f"Loan repayment {loan_id}",
        loan_id=loan_id,
        merchant_id=merchant["merchant_id"] if merchant else None,
        risk_score=74 if merchant else 8,
        risk_category="High Risk" if merchant else "Low Risk",
        detection_reasons=["Loan repayment directed to merchant account"] if merchant else [],
        skip_balance_check=True,
    )
    new_repaid = round(float(loan.get("repaid_amount", 0.0)) + req.amount, 2)
    db.update_one("loans", {"loan_id": loan_id}, {"$set": {"repaid_amount": new_repaid}})
    await ws_manager.broadcast("transaction", txn)
    return {"loan": {**loan, "repaid_amount": new_repaid}, "transaction": txn}


@router.post("/xray")
def loan_app_xray(req: LoanXRayRequest):
    if req.lender_id:
        lender = db.find_one("lenders", {"lender_id": req.lender_id})
        if lender:
            adv = req.advertised_amount
            fee = round(adv * float(lender.get("processing_fee_pct", 0.0)) / 100.0, 2)
            req = LoanXRayRequest(
                lender_id=req.lender_id,
                app_name=lender["name"],
                regulated_entity=bool(lender.get("regulated_entity", False)),
                disclosed_permissions=lender.get("disclosed_permissions", []),
                privacy_policy_present=bool(lender.get("privacy_policy_url")),
                kfs_disclosed=bool(lender.get("kfs_disclosed", False)),
                advertised_apr=float(lender.get("advertised_apr", 20.0)),
                advertised_amount=adv,
                disbursed_amount=round(adv - fee, 2),
                processing_fee=fee,
                tenure_days=req.tenure_days,
                repayment_terms_clear=int(lender.get("repayment_clarity_score", 0)) >= 60,
            )
    return run_loan_app_xray(req)
