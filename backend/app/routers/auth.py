from __future__ import annotations

import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.database import db
from app.models.schemas import LoginRequest, RegisterRequest
from app.security import create_access_token, get_current_user, hash_password, record_audit_log, verify_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register")
def register(req: RegisterRequest):
    if db.find_one("users", {"email": req.email.lower()}):
        raise HTTPException(status_code=400, detail="Email is already registered")

    uid = f"USR-{secrets.token_hex(4).upper()}"
    handle = (req.upi_handle or req.email.split("@")[0]).lower().replace(" ", "")
    upi_id = handle if "@" in handle else f"{handle}@kavach"
    if db.find_one("wallets", {"upi_id": upi_id}):
        upi_id = f"{handle}.{secrets.token_hex(2)}@kavach"

    now = datetime.now(timezone.utc).isoformat()
    user_doc = {
        "user_id": uid,
        "name": req.name,
        "email": req.email.lower(),
        "password_hash": hash_password(req.password),
        "role": req.role,
        "upi_id": upi_id,
        "synthetic": True,
        "created_at": now,
    }
    db.insert_one("users", user_doc)

    wallet_doc = {
        "wallet_id": f"WAL-{uid}",
        "owner_id": uid,
        "owner_name": req.name,
        "upi_id": upi_id,
        "balance": round(float(req.initial_balance), 2),
        "currency": "INR",
        "status": "active",
        "updated_at": now,
    }
    db.insert_one("wallets", wallet_doc)
    db.insert_one(
        "accounts",
        {
            "account_id": f"ACC-{uid}",
            "owner_id": uid,
            "upi_id": upi_id,
            "bank_name": "KAVACH Synthetic Bank",
            "account_masked": f"XXXX-XXXX-{uid[-3:]}",
            "status": "active",
        },
    )

    token = create_access_token(uid, user_doc["email"], req.role, req.name)
    record_audit_log(uid, req.role, "user_registered", "user", uid, {"upi_id": upi_id})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {k: v for k, v in user_doc.items() if k != "password_hash"},
        "wallet": wallet_doc,
    }


@router.post("/login")
def login(req: LoginRequest):
    user = db.find_one("users", {"email": req.email.lower()})
    if not user or not verify_password(req.password, user.get("password_hash", "")):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    token = create_access_token(user["user_id"], user["email"], user["role"], user["name"])
    wallet = db.find_one("wallets", {"upi_id": user.get("upi_id")})
    record_audit_log(user["user_id"], user["role"], "user_login", "user", user["user_id"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {k: v for k, v in user.items() if k != "password_hash"},
        "wallet": wallet,
    }


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    wallet = db.find_one("wallets", {"upi_id": user.get("upi_id")})
    return {"user": user, "wallet": wallet}
