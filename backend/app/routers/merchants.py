from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.database import db
from app.intelligence.merchant_drift import analyze_merchant_drift

router = APIRouter(prefix="/api/merchants", tags=["Merchants"])


@router.get("")
def list_merchants():
    merchants = db.find_many("merchants", limit=200)
    txns = db.find_many("transactions", limit=1000)
    out = []
    for m in merchants:
        drift = analyze_merchant_drift(m, txns)
        out.append({**m, "drift_analysis": drift})
    return {"merchants": out}


@router.get("/{merchant_id}/drift")
def merchant_drift(merchant_id: str):
    merchant = db.find_one("merchants", {"merchant_id": merchant_id}) or db.find_one("merchants", {"upi_id": merchant_id})
    if not merchant:
        raise HTTPException(status_code=404, detail="Merchant not found")
    txns = db.find_many("transactions", limit=1000)
    return analyze_merchant_drift(merchant, txns)
