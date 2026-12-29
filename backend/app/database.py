from __future__ import annotations

import copy
import json
import threading
from pathlib import Path
from typing import Any

from app.config import settings

COLLECTIONS = [
    "users",
    "wallets",
    "accounts",
    "transactions",
    "ledger_entries",
    "merchants",
    "borrowers",
    "lenders",
    "loans",
    "simulated_pan_profiles",
    "crypto_transactions",
    "fraud_alerts",
    "scam_fingerprints",
    "entity_relationships",
    "ai_investigations",
    "risk_assessments",
    "investigation_feedback",
    "audit_logs",
    "simulation_scenarios",
    "conversation_analyses",
    "emergency_sessions",
    "voice_analyses",
    "agreement_analyses",
]


def _matches_filter(doc: dict[str, Any], query: dict[str, Any] | None) -> bool:
    if not query:
        return True
    for key, val in query.items():
        if key == "$or":
            if not any(_matches_filter(doc, sub) for sub in val):
                return False
            continue
        doc_val = doc.get(key)
        if isinstance(val, dict):
            for op, target in val.items():
                if op == "$in":
                    if doc_val not in target:
                        return False
                elif op == "$ne":
                    if doc_val == target:
                        return False
                elif op == "$gte":
                    if doc_val is None or doc_val < target:
                        return False
                elif op == "$lte":
                    if doc_val is None or doc_val > target:
                        return False
                elif op == "$gt":
                    if doc_val is None or doc_val <= target:
                        return False
                elif op == "$lt":
                    if doc_val is None or doc_val >= target:
                        return False
                else:
                    return False
        else:
            if doc_val != val:
                return False
    return True


def _apply_update(doc: dict[str, Any], update: dict[str, Any]) -> None:
    if "$set" in update:
        for k, v in update["$set"].items():
            doc[k] = copy.deepcopy(v)
    if "$inc" in update:
        for k, v in update["$inc"].items():
            doc[k] = (doc.get(k) or 0) + v
    if "$push" in update:
        for k, v in update["$push"].items():
            arr = doc.setdefault(k, [])
            if isinstance(arr, list):
                arr.append(copy.deepcopy(v))


class KavachDatabase:
    """
    Unified repository supporting all 23 KAVACH MongoDB collections.
    - Uses real MongoDB via PyMongo when MONGODB_URL is configured and reachable.
    - Automatically falls back to a thread-safe, JSON-persisted Mongo-compatible
      in-memory store so the ecosystem runs cleanly with zero external setup.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.mode: str = "memory_json"
        self._client = None
        self._mongo_db = None
        self._store: dict[str, list[dict[str, Any]]] = {c: [] for c in COLLECTIONS}
        self._store_path = Path(settings.local_store_path)
        self._init_backend()

    def _init_backend(self) -> None:
        if settings.mongodb_url:
            try:
                from pymongo import MongoClient

                client = MongoClient(settings.mongodb_url, serverSelectionTimeoutMS=2000)
                client.admin.command("ping")
                self._client = client
                self._mongo_db = client[settings.mongodb_db]
                self.mode = "mongodb"
                self._ensure_indexes()
                return
            except Exception:
                self.mode = "memory_json"

        self._load_local()

    def _ensure_indexes(self) -> None:
        if self.mode != "mongodb" or self._mongo_db is None:
            return
        self._mongo_db["users"].create_index("email", unique=True)
        self._mongo_db["users"].create_index("user_id", unique=True)
        self._mongo_db["wallets"].create_index("upi_id", unique=True)
        self._mongo_db["transactions"].create_index("idempotency_key", unique=True)
        self._mongo_db["transactions"].create_index("timestamp")
        self._mongo_db["ledger_entries"].create_index("txn_id")
        self._mongo_db["merchants"].create_index("merchant_id", unique=True)
        self._mongo_db["loans"].create_index("loan_id", unique=True)
        self._mongo_db["fraud_alerts"].create_index("alert_id", unique=True)
        self._mongo_db["scam_fingerprints"].create_index("fingerprint_id", unique=True)
        self._mongo_db["audit_logs"].create_index("timestamp")
        self._mongo_db["conversation_analyses"].create_index("analysis_id", unique=True)
        self._mongo_db["emergency_sessions"].create_index("session_id", unique=True)
        self._mongo_db["emergency_sessions"].create_index("status")
        self._mongo_db["voice_analyses"].create_index("analysis_id", unique=True)
        self._mongo_db["agreement_analyses"].create_index("analysis_id", unique=True)

    def _load_local(self) -> None:
        with self._lock:
            if self._store_path.exists():
                try:
                    raw = json.loads(self._store_path.read_text(encoding="utf-8"))
                    for c in COLLECTIONS:
                        self._store[c] = raw.get(c, [])
                    return
                except Exception:
                    pass
            self._store = {c: [] for c in COLLECTIONS}

    def _save_local(self) -> None:
        if self.mode != "memory_json":
            return
        try:
            self._store_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._store_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._store, indent=2, default=str), encoding="utf-8")
            tmp.replace(self._store_path)
        except Exception:
            pass

    @staticmethod
    def _clean(doc: dict[str, Any] | None) -> dict[str, Any] | None:
        if doc is None:
            return None
        out = copy.deepcopy(doc)
        out.pop("_id", None)
        return out

    def insert_one(self, collection: str, doc: dict[str, Any], persist: bool = True) -> dict[str, Any]:
        clean_doc = copy.deepcopy(doc)
        clean_doc.pop("_id", None)
        if self.mode == "mongodb" and self._mongo_db is not None:
            self._mongo_db[collection].insert_one(copy.deepcopy(clean_doc))
            return clean_doc
        with self._lock:
            self._store.setdefault(collection, []).append(clean_doc)
            if persist:
                self._save_local()
        return copy.deepcopy(clean_doc)

    def find_one(self, collection: str, query: dict[str, Any]) -> dict[str, Any] | None:
        if self.mode == "mongodb" and self._mongo_db is not None:
            return self._clean(self._mongo_db[collection].find_one(query))
        with self._lock:
            for doc in self._store.get(collection, []):
                if _matches_filter(doc, query):
                    return copy.deepcopy(doc)
        return None

    def find_many(
        self,
        collection: str,
        query: dict[str, Any] | None = None,
        sort_by: str | None = None,
        descending: bool = True,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        if self.mode == "mongodb" and self._mongo_db is not None:
            cursor = self._mongo_db[collection].find(query or {})
            if sort_by:
                cursor = cursor.sort(sort_by, -1 if descending else 1)
            if limit:
                cursor = cursor.limit(limit)
            return [self._clean(d) for d in cursor if d is not None]
        with self._lock:
            items = [copy.deepcopy(d) for d in self._store.get(collection, []) if _matches_filter(d, query)]
        if sort_by:
            items.sort(key=lambda d: str(d.get(sort_by, "")), reverse=descending)
        return items[:limit] if limit else items

    def update_one(
        self,
        collection: str,
        query: dict[str, Any],
        update: dict[str, Any],
        upsert: bool = False,
        persist: bool = True,
    ) -> bool:
        if self.mode == "mongodb" and self._mongo_db is not None:
            res = self._mongo_db[collection].update_one(query, update, upsert=upsert)
            return bool(res.modified_count or res.upserted_id)
        with self._lock:
            for doc in self._store.get(collection, []):
                if _matches_filter(doc, query):
                    _apply_update(doc, update)
                    if persist:
                        self._save_local()
                    return True
            if upsert:
                new_doc = copy.deepcopy({k: v for k, v in query.items() if not isinstance(v, dict)})
                _apply_update(new_doc, update)
                self._store.setdefault(collection, []).append(new_doc)
                if persist:
                    self._save_local()
                return True
        return False

    def count(self, collection: str, query: dict[str, Any] | None = None) -> int:
        if self.mode == "mongodb" and self._mongo_db is not None:
            return int(self._mongo_db[collection].count_documents(query or {}))
        with self._lock:
            return sum(1 for d in self._store.get(collection, []) if _matches_filter(d, query))

    def clear_all(self) -> None:
        if self.mode == "mongodb" and self._mongo_db is not None:
            for c in COLLECTIONS:
                self._mongo_db[c].delete_many({})
            return
        with self._lock:
            self._store = {c: [] for c in COLLECTIONS}
            self._save_local()

    def flush(self) -> None:
        with self._lock:
            self._save_local()

    def lock(self) -> threading.RLock:
        return self._lock

    def collection_stats(self) -> dict[str, int]:
        return {c: self.count(c) for c in COLLECTIONS}


db = KavachDatabase()
