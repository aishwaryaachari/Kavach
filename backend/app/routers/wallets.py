from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.database import db
from app.security import get_current_user

router = APIRouter(prefix="/api/wallets", tags=["Wallets & Ledger"])


@router.get("/me")
def my_wallet(user: dict = Depends(get_current_user)):
    wallet = db.find_one("wallets", {"upi_id": user.get("upi_id")})
    if not wallet:
        raise HTTPException(status_code=404, detail="Wallet not found")
    return wallet


@router.get("/directory")
def wallet_directory():
    wallets = db.find_many("wallets", limit=200)
    return [
        {
            "upi_id": w.get("upi_id"),
            "owner_name": w.get("owner_name"),
            "status": w.get("status"),
        }
        for w in wallets
    ]


@router.get("/lookup/{upi_id}")
def lookup_recipient(upi_id: str):
    wallet = db.find_one("wallets", {"upi_id": upi_id})
    if not wallet:
        raise HTTPException(status_code=404, detail=f"Recipient '{upi_id}' not found")
    merchant = db.find_one("merchants", {"upi_id": upi_id})
    latest_assessment = db.find_many("risk_assessments", {"entity_id": upi_id}, sort_by="timestamp", limit=1)
    return {
        "upi_id": wallet["upi_id"],
        "name": wallet.get("owner_name"),
        "is_merchant": bool(merchant),
        "merchant_category": merchant.get("category") if merchant else None,
        "verified": bool(merchant.get("verified")) if merchant else True,
        "latest_risk_score": latest_assessment[0]["risk_score"] if latest_assessment else (merchant.get("risk_score", 0) if merchant else 0),
    }


@router.get("/{upi_id}/ledger")
def wallet_ledger(upi_id: str):
    entries = db.find_many("ledger_entries", {"upi_id": upi_id}, sort_by="timestamp", limit=100)
    return {"upi_id": upi_id, "entries": entries}
