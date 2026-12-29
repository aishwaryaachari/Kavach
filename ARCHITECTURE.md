# KAVACH — System Architecture & Implementation Blueprint

> **Important System Boundary:** KAVACH is a self-contained simulation environment using 100% synthetic identities, balances, PAN-linked profiles, crypto destinations, loans, and transactions. It does not connect to NPCI, real UPI rails, Google Pay, PhonePe, or real financial institutions.

## 1. High-Level Architecture

```
┌──────────────────────┐  ┌──────────────────────────┐  ┌──────────────────────────────┐
│  KAVACH UPI          │  │  KAVACH Digital Lending  │  │  KAVACH Central Intelligence │
│  (Flutter Mobile)    │  │  Platform (React + TW)   │  │  Dashboard (React + TW)      │
│  - Simulated Wallet  │  │  - Borrower / Lender UI  │  │  - Executive Overview        │
│  - QR Generate/Scan  │  │  - Loan App & KFS X-Ray  │  │  - Live Txn Feed (WS)        │
│  - Pre-Pay Intercep. │  │  - Disburse & Repay Sim  │  │  - Fraud Graph (Cytoscape)   │
└──────────┬───────────┘  └────────────┬─────────────┘  │  - Scam Lifecycle Simulator  │
           │ REST + WS                 │ REST + WS       │  - Multi-Agent Activity      │
           └──────────────┬────────────┘                └──────────────┬───────────────┘
                          ▼                                            │
              ┌────────────────────────────────────────────────────────┘
              │  FastAPI Shared Backend (REST + WebSockets + JWT RBAC)
              │  ├── Atomic Ledger & Idempotent Wallet Engine
              │  ├── Lending & Digital Loan App X-Ray Service
              │  ├── Intelligence Engine (IF, XGBoost/RF, Drift, Scam DNA, NetworkX, Lifecycle)
              │  ├── 9-Agent Investigation Orchestrator (StateGraph / LangGraph compatible)
               │  ├── Explainable Conversation Scam Detector (offline NLP/rules)
               │  ├── AI Voice Scam Detector (audio metadata + transcript phrase rules)
               │  ├── Smart Loan Agreement Analyzer (PDF/DOCX/TXT clause extraction + X-Ray)
               │  ├── Emergency Protection Service (payment freeze + complaint draft)
              │  └── Deterministic Synthetic Seed & Scam Lifecycle Simulator
              ▼
   ┌──────────────────────────────────────────────────────────────┐
   │  Data Layer (23 MongoDB Collections)                         │
   │  PyMongo/MongoDB when MONGODB_URL is set, or automatic       │
   │  JSON-persisted MongoDB-compatible store for zero-setup dev  │
   └──────────────────────────────────────────────────────────────┘
```

## 2. Database Collections (23)

| # | Collection | Purpose | Key Indexes |
|---|---|---|---|
| 1 | `users` | Auth accounts, roles (`user`, `merchant`, `lender`, `investigator`, `admin`), password hashes | `email` (unique), `user_id` (unique) |
| 2 | `wallets` | Simulated UPI IDs and atomic balance tracking | `upi_id` (unique), `owner_id` |
| 3 | `accounts` | Simulated bank account identifiers linked to users/merchants/lenders | `account_id` (unique), `owner_id` |
| 4 | `transactions` | Simulated transfers with `idempotency_key`, risk score, status, detection reasons | `idempotency_key` (unique), `sender_upi`, `receiver_upi`, `timestamp` |
| 5 | `ledger_entries` | Immutable double-entry balance-changing records | `txn_id`, `wallet_id`, `timestamp` |
| 6 | `merchants` | Merchant profiles, category, baseline metrics, current drift score | `merchant_id` (unique), `upi_id` |
| 7 | `borrowers` | Borrower profiles linked to synthetic PAN & user ID | `borrower_id` (unique), `user_id` |
| 8 | `lenders` | Lender profiles, regulated entity flag, disclosed permissions, KFS metadata | `lender_id` (unique) |
| 9 | `loans` | Loan applications, advertised vs disbursed amount, APR, fees, repayment schedule | `loan_id` (unique), `borrower_id`, `lender_id` |
| 10 | `simulated_pan_profiles` | Synthetic PAN-linked identity clusters | `pan_id` (unique) |
| 11 | `crypto_transactions` | Simulated transfers to crypto exchange destinations | `crypto_txn_id` (unique), `source_account_id` |
| 12 | `fraud_alerts` | Explainable alerts with score, category, evidence, status | `alert_id` (unique), `entity_id`, `severity` |
| 13 | `scam_fingerprints` | Behavioral DNA vectors & similarity clusters | `fingerprint_id` (unique), `entity_id` |
| 14 | `entity_relationships` | Cross-domain graph edges with timestamp, source, confidence | `source_id`, `target_id`, `relationship_type` |
| 15 | `ai_investigations` | Structured multi-agent outputs & narrative reports | `investigation_id` (unique), `entity_id` |
| 16 | `risk_assessments` | Weighted 0–100 assessments & recommended policy actions | `assessment_id` (unique), `entity_id` |
| 17 | `investigation_feedback` | Investigator labels (`confirmed_suspicious`, `suspected`, `false_positive`, `needs_investigation`) | `alert_id`, `created_at` |
| 18 | `audit_logs` | Immutable security, transaction, policy, and model-feedback audit trail | `actor_id`, `action`, `timestamp` |
| 19 | `simulation_scenarios` | Repeatable scam simulator configurations and run states | `scenario_id` (unique) |
| 20 | `conversation_analyses` | Explainable phrase-level scam detection on pasted WhatsApp/SMS/Telegram messages | `analysis_id` (unique) |
| 21 | `emergency_sessions` | Active/historical Emergency Protection freezes, reports, and official guidance | `session_id` (unique), `status` |
| 22 | `voice_analyses` | Explainable voice scam reports with timestamped highlights, impersonation/OTP signals, and audio metadata | `analysis_id` (unique), `created_at` |
| 23 | `agreement_analyses` | Extracted loan agreement clauses, highlighted excerpts, and extended X-Ray scores | `analysis_id` (unique), `created_at` |

## 3. Core API Contract Summary

- `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`
- `GET /api/wallets/me`, `GET /api/wallets/{upi_id}`, `GET /api/wallets/lookup/{upi_id}`, `GET /api/wallets/{upi_id}/ledger`
- `POST /api/transactions/precheck` — **Pre-Payment Fraud Interception**
- `POST /api/transactions/send` — Idempotent atomic transfer with policy check (`allow`, `warn`, `hold`, `reject`)
- `GET /api/transactions`, `POST /api/transactions/report`
- `GET /api/merchants`, `GET /api/merchants/{merchant_id}`, `GET /api/merchants/{merchant_id}/drift`
- `GET /api/lending/borrowers`, `POST /api/lending/borrowers`
- `GET /api/lending/lenders`, `POST /api/lending/lenders`
- `GET /api/lending/loans`, `POST /api/lending/loans/apply`, `POST /api/lending/loans/{loan_id}/approve`, `POST /api/lending/loans/{loan_id}/disburse`, `POST /api/lending/loans/{loan_id}/repay`
- `POST /api/lending/xray` — **Digital Loan App X-Ray**
- `GET /api/intelligence/overview`, `GET /api/intelligence/alerts`, `GET /api/intelligence/graph`, `GET /api/intelligence/money-trail/{entity_id}`
- `GET /api/intelligence/scam-dna`, `GET /api/intelligence/drift`, `GET /api/intelligence/lifecycle`
- `GET /api/investigations`, `POST /api/investigations`, `PATCH /api/investigations/{id}`, `POST /api/investigations/feedback`, `GET /api/investigations/audit-logs`, `GET /api/investigations/model-metrics`
- `GET /api/agents/status`, `POST /api/agents/investigate/{entity_id}`
- `GET /api/simulator/scenarios`, `POST /api/simulator/{scenario_id}/start`, `POST /api/simulator/pause`, `POST /api/simulator/reset`, `POST /api/simulator/replay`, `POST /api/simulator/demo`
- `GET /api/conversation/examples`, `POST /api/conversation/analyze`, `GET /api/conversation/analyses` — **AI Scam Conversation Detector** (pre-payment phrase-level explanation)
- `GET /api/voice/examples`, `GET /api/voice/demo-audio/{sample_id}`, `POST /api/voice/analyze`, `POST /api/voice/analyze-transcript`, `GET /api/voice/analyses` — **AI Voice Scam Detector** (audio metadata inspection + timestamped transcript phrase highlighting; offline ASR via optional `faster-whisper`)
- `GET /api/lending/agreement/examples`, `GET /api/lending/agreement/sample-file/{sample_id}`, `POST /api/lending/agreement/analyze`, `POST /api/lending/agreement/analyze-text`, `GET /api/lending/agreement/analyses` — **Smart Loan Agreement Analyzer** (PDF/DOCX/TXT/MD extraction, clause highlights, X-Ray extension)
- `GET /api/emergency/resources`, `GET /api/emergency/status`, `GET /api/emergency/sessions`, `POST /api/emergency/activate`, `POST /api/emergency/deactivate`, `POST /api/emergency/report` — **Emergency Financial Protection Mode** (enforced in `/api/transactions/send` with HTTP 423; accepts `conversation_analysis_id` or `voice_analysis_id`)
- `WS /ws/events` — Real-time transactions, alerts, conversation/voice/agreement analyses, emergency protection events, agent logs, and simulator status

## 4. End-to-End Hackathon Demonstration Script

1. Open **Central Intelligence Dashboard** (`http://localhost:5173`) and view normal baseline metrics for **Sharma Fresh Mart** (`sharma.mart@kavach`).
2. Open **Digital Lending Platform** (`http://localhost:5174`) and inspect **QuickCash Rapid** via the **Digital Loan App X-Ray** (discrepancy between advertised vs disbursed amount, high APR, excessive permissions, missing KFS clarity).
3. In the Dashboard **Simulator**, click **Run Full Hackathon Demo** (or start `merchant_mule_account`). Watch live transactions hit the WebSocket feed, merchant drift spike, Scam DNA cluster match, cross-domain graph expand, and all 9 specialist agents run and produce an explainable report.
4. Open **KAVACH UPI** (Flutter app) and try paying `sharma.mart@kavach` ₹15,000. Pre-Payment Fraud Interception displays the live risk score, evidence bullets, and policy action (warn/hold/reject).
5. In the Dashboard **Investigations** tab, review the money trail (clearly separating *Observed*, *Inferred*, and *Predicted* hops), add investigator notes, and submit controlled feedback (`confirmed_suspicious` or `false_positive`).
6. Open **Scam Message Detector** in the Dashboard (or **Scam Detector** in KAVACH UPI), paste a suspicious WhatsApp/SMS/Telegram message (or click a demo sample), and see the exact sentences, phrases, manipulation tactics, and extracted UPI IDs/links/deadlines highlighted with plain-language explanations.
7. From a high-risk analysis, tap **Activate Emergency Protection** (or the dedicated red emergency button in KAVACH UPI). Simulated outgoing payments are paused at the backend, fraud-prevention instructions and bank-contact steps are shown, a suspicious transaction report and complaint draft are generated, and official Indian cybercrime reporting details (1930 · cybercrime.gov.in) are displayed. Deactivate protection when safe.
8. Open **AI Voice Scam Detector** in the Dashboard (or **Voice Scam Detector** in KAVACH UPI) and run a demo call or upload an audio recording with its transcript. See timestamped highlighted phrases for fake bank/authority impersonation, OTP/PIN harvesting, urgency, and payment pressure, then activate Emergency Protection from the report.
9. Open **Agreement Analyzer** in the Lending Platform (or **Loan Agreement Analyzer** in the Dashboard / KAVACH UPI) and upload a sample or real `.pdf`/`.docx`/`.txt` loan agreement. Review the extracted interest rate, processing fee, hidden charges, repayment amount, late penalties, tenure, sensitive permissions, and highlighted clause excerpts with page references.
