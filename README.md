# KAVACH — AI-Powered Financial Fraud Detection & Prevention Ecosystem

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18+-61DAFB?logo=react&logoColor=black)
![Flutter](https://img.shields.io/badge/Flutter-Mobile-02569B?logo=flutter&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-23_Collections-47A248?logo=mongodb&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

> **Simulation Notice:** KAVACH is a self-contained prototype using 100% synthetic identities, balances, PAN-linked profiles, loans, crypto destinations, and transactions. It does not connect to NPCI, real UPI rails, Google Pay, PhonePe, or real financial institutions.

**KAVACH** is an end-to-end financial fraud detection, interception, and user-protection ecosystem designed to stop digital payment scams, predatory lending, phishing messages, and impersonation calls *before* money leaves a user's account.

It combines a shared **FastAPI intelligence backend**, a **Central Intelligence Dashboard**, a **Digital Lending Platform**, and the **KAVACH UPI mobile app** with real-time WebSocket updates and explainable AI.

---

## Key Features

### Real-Time Fraud Prevention & User Safety
- **Pre-Payment Fraud Interception** (`/api/transactions/precheck`) — Evaluates recipient risk, merchant drift, and behavioral signals before a transfer is confirmed, returning an explainable risk score (0–100) and policy action (`allow`, `warn`, `hold`, `reject`).
- **AI Scam Conversation Detector** (`/api/conversation/analyze`) — Highlights manipulation, urgency, fake rewards, OTP/PIN harvesting, payment requests, and impersonation tactics inside pasted WhatsApp, SMS, or Telegram messages.
- **AI Voice Scam Detector** (`/api/voice/*`) — Analyzes uploaded call recordings or transcripts (`.txt`, `.srt`, `.vtt`) to inspect audio metadata and flag fake bank/authority impersonation, OTP harvesting, urgency, and payment-pressure statements with timestamps.
- **Smart Loan Agreement Analyzer** (`/api/lending/agreement/*`) — Extracts text from `.pdf`, `.docx`, `.txt`, and `.md` loan agreements to surface actual interest rates, processing fees, hidden charges, repayment amounts, late-payment penalties, tenure, and sensitive app permissions with page references and an extended X-Ray score.
- **Digital Loan App X-Ray** (`/api/lending/xray`) — Compares advertised vs. disbursed amounts, effective APR, excessive permissions, and Key Fact Statement (KFS) clarity.
- **Emergency Financial Protection Mode** (`/api/emergency/*`) — Backend-enforced temporary pause on simulated outgoing payments (HTTP `423`), instant fraud-prevention checklist, evidence-linked complaint draft generation, and official Indian cybercrime reporting guidance (`1930` / `cybercrime.gov.in`).

### Hybrid Intelligence & Multi-Agent Engine
- **Atomic Double-Entry Wallet Ledger** with idempotency keys and JWT role-based access control (`user`, `merchant`, `lender`, `investigator`, `admin`).
- **Hybrid Detection Pipeline** — Isolation Forest, Merchant Drift tracking, Scam DNA similarity clustering, NetworkX cross-domain Fraud Graph, Predictive Money Trail (*Observed*, *Inferred*, and *Predicted* hops), and a 7-Stage Scam Lifecycle model.
- **9-Agent Investigation Orchestrator** — Automated multi-agent analysis producing structured, explainable investigation reports.
- **Scam Lifecycle Simulator** — 6 repeatable scenarios plus a one-click **Run Full Hackathon Demo** mode streamed live over WebSockets (`WS /ws/events`).

---

## Architecture

```mermaid
flowchart TB
    subgraph Clients["Client Applications"]
        UPI["KAVACH UPI Mobile App<br/>(Flutter)"]
        LEND["Digital Lending Platform<br/>(React + Tailwind CSS :5174)"]
        DASH["Central Intelligence Dashboard<br/>(React + Tailwind + Cytoscape :5173)"]
    end

    subgraph Backend["Shared FastAPI Backend (:8000)"]
        API["REST API + WebSockets + JWT RBAC"]
        LEDGER["Atomic Double-Entry Ledger<br/>& Pre-Payment Interception"]
        INTEL["Hybrid Intelligence Engine<br/>(IF, Drift, Scam DNA, NetworkX)"]
        AGENTS["9-Agent Investigation Orchestrator"]
        SAFETY["AI Safety Engines<br/>(Message, Voice, Agreement, Emergency)"]
    end

    subgraph Data["Data Layer (23 Collections)"]
        DB[("MongoDB via PyMongo<br/>or JSON Fallback for Local Dev")]
    end

    UPI <-->|REST + WS| API
    LEND <-->|REST + WS| API
    DASH <-->|REST + WS| API
    API --> LEDGER
    API --> INTEL
    API --> AGENTS
    API --> SAFETY
    LEDGER --> DB
    INTEL --> DB
    AGENTS --> DB
    SAFETY --> DB
```

For the full 23-collection schema and API contract, see [ARCHITECTURE.md](./ARCHITECTURE.md).

---

## Repository Structure

```text
kavach/
├── backend/              # FastAPI backend, ML/intelligence engines, 9-agent orchestrator, tests
├── dashboard/            # Central Intelligence Dashboard (React, Vite, Tailwind, Recharts, Cytoscape.js)
├── lending-platform/     # Digital Lending Platform with Loan App X-Ray & Agreement Analyzer (React, Vite)
├── kavach_upi/           # KAVACH UPI mobile application (Flutter)
├── docker-compose.yml    # Full-stack local orchestration with MongoDB
├── ARCHITECTURE.md       # Detailed system architecture, collections, and demo walkthrough
└── README.md
```

---

## Quick Start

### Option 1: Run Locally

#### 1. Start the FastAPI Backend
```powershell
cd backend
python run.py
```
- API Base URL: `http://localhost:8000`
- Interactive Swagger Docs: `http://localhost:8000/docs`

> **Zero-Setup Database:** When `MONGODB_URL` is configured, the backend connects to MongoDB via PyMongo. Otherwise, it automatically uses a persistent local JSON fallback store so you can run the project immediately without installing MongoDB.

#### 2. Start the Central Intelligence Dashboard
```powershell
cd dashboard
npm install
npm run dev
```
Open `http://localhost:5173` and click **Run Full Hackathon Demo** to stream live transactions, alerts, fraud graphs, and multi-agent investigations.

#### 3. Start the Digital Lending Platform
```powershell
cd lending-platform
npm install
npm run dev
```
Open `http://localhost:5174` to run the **Digital Loan App X-Ray** or upload a loan agreement in the **Agreement Analyzer**.

#### 4. Run the KAVACH UPI Flutter App
```powershell
cd kavach_upi
flutter pub get
flutter run
```

### Option 2: Run with Docker Compose (with MongoDB)
```powershell
docker compose up --build
```

---

## Demo Accounts

| Role | Email | Password |
|---|---|---|
| User (Rohan) | `rohan@kavach.sim` | `kavach123` |
| Investigator | `investigator@kavach.sim` | `kavach123` |
| Admin | `admin@kavach.sim` | `kavach123` |

---

## Core API Endpoints

| Domain | Endpoints |
|---|---|
| **Auth & Wallets** | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `GET /api/wallets/me` |
| **Transactions** | `POST /api/transactions/precheck`, `POST /api/transactions/send`, `GET /api/transactions`, `POST /api/transactions/report` |
| **Lending & X-Ray** | `POST /api/lending/xray`, `GET /api/lending/loans`, `POST /api/lending/loans/apply`, `POST /api/lending/loans/{loan_id}/disburse` |
| **Loan Agreement Analyzer** | `POST /api/lending/agreement/analyze`, `POST /api/lending/agreement/analyze-text`, `GET /api/lending/agreement/examples` |
| **Intelligence & Graph** | `GET /api/intelligence/overview`, `GET /api/intelligence/alerts`, `GET /api/intelligence/graph`, `GET /api/intelligence/money-trail/{entity_id}` |
| **Agents & Simulator** | `GET /api/agents/status`, `POST /api/agents/investigate/{entity_id}`, `POST /api/simulator/demo` |
| **Scam Message Detector** | `POST /api/conversation/analyze`, `GET /api/conversation/examples`, `GET /api/conversation/analyses` |
| **Voice Scam Detector** | `POST /api/voice/analyze`, `POST /api/voice/analyze-transcript`, `GET /api/voice/examples` |
| **Emergency Protection** | `GET /api/emergency/status`, `POST /api/emergency/activate`, `POST /api/emergency/deactivate`, `POST /api/emergency/report` |
| **Real-Time Events** | `WS /ws/events` |

---

## Testing

Run the automated end-to-end backend test suite:

```powershell
python backend/tests/test_e2e.py
```

---

## Disclaimer

This project is built strictly for educational, research, and hackathon demonstration purposes. All data, financial entities, phone numbers, and transaction flows are synthetic. For real cybercrime emergencies in India, call **1930** or report at [cybercrime.gov.in](https://cybercrime.gov.in).
