# KAVACH — AI-Powered Financial Fraud Detection & Prevention Ecosystem

> **Simulation Notice:** KAVACH is a self-contained prototype using 100% synthetic identities, balances, PAN profiles, loans, crypto destinations, and transactions. It does not connect to NPCI, Google Pay, PhonePe, or real financial institutions.

## Components Built

1. **Shared Backend (`backend/`)** — Python FastAPI + WebSockets + JWT RBAC + 21 MongoDB collections (PyMongo when `MONGODB_URL` is set, automatic persistent JSON fallback for zero-setup local dev)
   - Atomic double-entry wallet ledger with idempotency keys
   - Pre-Payment Fraud Interception (`/api/transactions/precheck`)
   - Digital Loan App X-Ray (`/api/lending/xray`)
   - Hybrid Intelligence Engine: Isolation Forest, Merchant Drift, Scam DNA, NetworkX Fraud Graph, Predictive Money Trail, 7-Stage Scam Lifecycle, Explainable 0–100 Risk Engine
   - 9-Agent Multi-Agent Investigation Orchestrator
   - 6-Scenario Scam Lifecycle Simulator + One-Click Hackathon Demo
   - **AI Scam Conversation Detector** (`/api/conversation/analyze`) — explainable phrase-level highlighting of manipulation, urgency, fake rewards, payment requests, OTP/PIN harvesting, and impersonation in pasted WhatsApp/SMS/Telegram messages
   - **Emergency Financial Protection Mode** (`/api/emergency/*`) — backend-enforced temporary pause on simulated outgoing payments, instant fraud-prevention instructions, suspicious transaction report & complaint draft, and official Indian cybercrime reporting guidance (1930 / cybercrime.gov.in)
2. **Central Intelligence Dashboard (`dashboard/`)** — React + Tailwind CSS + Recharts + Cytoscape.js (`http://localhost:5173`)
3. **Digital Lending Platform (`lending-platform/`)** — React + Tailwind CSS (`http://localhost:5174`)
4. **KAVACH UPI Mobile App (`kavach_upi/`)** — Flutter app with simulated wallet, transaction history, suspicious recipient reporting, real-time Pre-Payment Fraud Interception warning dialog, AI Scam Conversation Detector, and dedicated Emergency Protection button

## Quick Start (Local)

### 1. Start the FastAPI Backend
```powershell
cd backend
python run.py
```
API docs: http://localhost:8000/docs

### 2. Start the Central Intelligence Dashboard
```powershell
cd dashboard
npm run dev
```
Open http://localhost:5173 and click **Run Full Hackathon Demo**.

### 3. Start the Digital Lending Platform
```powershell
cd lending-platform
npm run dev
```
Open http://localhost:5174 and run the **Digital Loan App X-Ray**.

### 4. Run the KAVACH UPI Flutter App
```powershell
cd kavach_upi
flutter pub get
flutter run
```
Demo login: `rohan@kavach.sim` / `kavach123` (or `admin@kavach.sim`, `investigator@kavach.sim`).

## Run with Docker Compose (with MongoDB)
```powershell
docker compose up --build
```

## Run Automated End-to-End Backend Test
```powershell
python backend/tests/test_e2e.py
```
