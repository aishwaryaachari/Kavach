# KAVACH — Master LLM Development Prompt

## 1. Your Role

Act as a world-class multidisciplinary engineering team consisting of:

- Senior Software Architect

- Full-Stack Developer

- AI/ML Engineer

- Financial Fraud Detection Specialist

- Multi-Agent AI Engineer

- Cybersecurity Engineer

- Database Architect

- UI/UX Designer

- Product Innovation Strategist

Your mission is to design and build **KAVACH — an AI-Powered Financial Fraud Detection and Prevention Ecosystem**.

Do not just create a basic dashboard or CRUD application. Build an innovative, connected, intelligent financial ecosystem that can detect suspicious financial behaviour, investigate fraud networks, predict potential money movement, and prevent suspicious transactions before they occur.

Think like an experienced product engineering team building a competition-winning hackathon project.

---

# 2. Project Vision

KAVACH is an integrated financial fraud intelligence platform that detects and prevents:

1. Task-based investment and payment scams.

2. Fraudulent digital lending activities.

3. Suspicious merchant behaviour.

4. Mule accounts and suspicious money movement.

5. Coordinated networks of potentially connected accounts.

6. Suspicious transfers to simulated cryptocurrency destinations.

7. Emerging fraud patterns and previously unseen scam behaviours.

The system should identify suspicious behaviour even when fraudsters change their UPI IDs, account numbers, merchant names, phone numbers, or other identifiers.

**Core philosophy: Detect behaviour, not just identities.**

KAVACH must combine traditional machine learning, graph analytics, behavioural intelligence, explainable risk scoring, and LLM-powered multi-agent investigations.

## Important system boundary

This is a self-contained simulation environment.

We are NOT integrating with Google Pay, PhonePe, NPCI, real UPI payment rails, real bank accounts, or actual financial institutions.

We are building our own simulated UPI application, wallets, accounts, merchants, loan platform, payment transactions, and financial intelligence system.

All financial records, PAN identities, crypto destinations, balances, and transactions must be synthetic.

Build the simulation as a realistic end-to-end prototype, but never represent simulated transactions as real financial data.

---

# 3. Overall Architecture

Build three interconnected applications powered by one central backend and intelligence engine.

### Application 1: KAVACH UPI — Flutter Mobile App

A simulated UPI payment application where users can:

- Register and log in.

- View their simulated wallet balance.

- View transaction history.

- Send and receive simulated payments.

- Scan and generate simulated QR codes.

- Manage their simulated UPI ID.

- View recipient information.

- Receive real-time fraud warnings before payment.

- Cancel or proceed with transactions according to the simulation's risk policy.

- View suspicious payment alerts.

- Report suspicious recipients.

**Most important feature: Pre-Payment Fraud Interception.**

Before completing a payment:

1. User enters the recipient and amount.

2. Flutter app sends transaction details to the backend.

3. Backend checks recipient history, behavioural patterns, merchant profile, connected entities, and previous risk assessments.

4. AI intelligence engine calculates a risk score.

5. App receives the risk assessment.

6. App displays an understandable warning.

Example:

"WARNING: This recipient shows suspicious financial activity."

Reasons:

- Unusual incoming payment activity.

- Connections to previously flagged accounts.

- Sudden transaction volume increase.

- Suspicious outgoing money movement.

Show:

- Risk score.

- Risk category.

- Evidence.

- Recommended action.

For high-risk simulated transactions, support configurable warning, hold, or rejection policies.

Never claim that this prototype can block real-world UPI payments.

---

### Application 2: KAVACH Digital Lending Platform — React Web App

Build a complete simulated digital lending ecosystem.

Include:

- Borrower registration.

- Lender profiles.

- Loan applications.

- Loan approval workflows.

- Loan disbursement simulation.

- Repayment tracking.

- Interest and processing fee calculations.

- Merchant accounts.

- Payment history.

- Simulated financial identities.

- Simulated PAN-linked profiles.

- Simulated account relationships.

- Loan transaction monitoring.

Create realistic scenarios involving potentially predatory or fraudulent lending practices.

Examples:

- Advertised loan amount differs from the actual disbursed amount.

- Unexpected processing charges.

- Unclear repayment conditions.

- Unusual repayment patterns.

- Suspicious transfers between borrowers and merchants.

- Merchant accounts receiving unusually large volumes of loan-related payments.

- Rapid movement of funds through multiple accounts.

Create a **Digital Loan App X-Ray** module.

It should examine simulated lending applications based on:

- Lender identity.

- Whether the lender is associated with a regulated entity.

- Disclosed permissions.

- Privacy policy.

- Key Fact Statement (KFS).

- Annual Percentage Rate (APR).

- Processing charges.

- Actual disbursed amount versus advertised amount.

- Repayment terms.

Do not automatically label a lender fraudulent merely because of high charges or unusual permissions. Provide evidence-based risk indicators.

---

### Application 3: KAVACH Central Intelligence Dashboard — React Web App

This is the central command centre of the entire ecosystem.

Build a premium, professional financial intelligence dashboard.

Include the following modules:

**A. Executive Overview**

- Total simulated transactions.

- Total simulated transaction volume.

- Suspicious transactions.

- High-risk accounts.

- Flagged merchants.

- Suspicious lending activity.

- Active investigations.

- Potential mule accounts.

- High-risk connected networks.

**B. Live Transaction Monitoring**

Display simulated financial events in real time using WebSockets.

Show:

- Sender.

- Receiver.

- Amount.

- Timestamp.

- Merchant.

- Transaction status.

- Risk score.

- Detection reason.

**C. Fraud Intelligence Centre**

Display:

- Active fraud patterns.

- Scam fingerprints.

- Behavioural anomalies.

- Suspicious account clusters.

- Merchant behaviour changes.

- Emerging risk trends.

**D. Investigation Management**

Allow administrators to:

- Open investigations.

- Examine connected entities.

- Review transaction evidence.

- View money trails.

- Generate AI investigation reports.

- Mark findings as confirmed, suspected, unverified, or false positive.

- Record investigator notes.

- Maintain audit history.

**E. AI Agent Activity Centre**

Display the status of each AI agent, its latest findings, investigation progress, and generated alerts.

---

# 4. Core Innovations — KAVACH Intelligence Engine

These innovations are essential. Implement them as functional features, not just attractive UI sections.

## Innovation 1: Scam DNA Fingerprinting

Develop a behavioural fingerprinting engine that identifies potentially related accounts even when their identifiers change.

Analyze:

- Transaction frequency.

- Average transaction amount.

- Incoming versus outgoing ratio.

- Time-of-day patterns.

- Number of unique senders.

- Number of unique receivers.

- Transaction escalation patterns.

- Merchant category changes.

- Shared counterparties.

- Network relationships.

- Fund movement behaviour.

Generate a behavioural fingerprint for suspicious entities.

Compare new entities with existing fingerprints to identify potential similarities.

Output:

- Fingerprint ID.

- Similarity score.

- Matching behavioural characteristics.

- Supporting transaction evidence.

- Confidence level.

Important: A similarity score indicates a possible connection, not proof that two accounts belong to the same person or criminal network.

## Innovation 2: Predictive Money Trail

Build graph-based financial flow analysis.

Track simulated money movement across:

- UPI IDs.

- Wallets.

- Bank account identifiers.

- Merchants.

- Borrowers.

- Lenders.

- Synthetic PAN-linked identities.

- Simulated cryptocurrency exchange accounts.

Visualize:

- Original source.

- Intermediate accounts.

- Final destination.

- Transaction amounts.

- Timestamps.

- Relationships.

- Suspicious transfers.

Add a predictive layer that estimates possible next destinations based on historical patterns.

Clearly distinguish:

- Observed transaction paths.

- Inferred relationships.

- Predicted future paths.

Never present a predicted destination as an actual transaction.

## Innovation 3: Merchant Behaviour Drift Detection

Establish a baseline for every merchant.

Monitor:

- Average transaction volume.

- Average transaction value.

- Unique sender count.

- Transaction frequency.

- Typical business hours.

- Incoming/outgoing ratio.

- Merchant category.

- Common counterparties.

- Fund transfer patterns.

Example:

A grocery merchant normally receives small retail payments. Suddenly, it receives hundreds of loan-related transfers from unrelated accounts and rapidly moves large amounts to other destinations.

KAVACH should:

1. Detect the behavioural deviation.

2. Compare it with the historical baseline.

3. Identify related accounts.

4. Investigate outgoing transactions.

5. Calculate the merchant risk score.

6. Generate an explanation.

7. Add relevant entities to the investigation graph.

Do not classify a merchant as fraudulent solely because its transaction volume increases.

## Innovation 4: Scam Lifecycle Prediction

Develop a model that identifies stages of potential task-based scams.

Simulated stages:

1. Initial recruitment.

2. Small payments to establish trust.

3. Increasing payment requests.

4. Larger deposit requests.

5. Suspicious fund movement.

6. Withdrawal restrictions.

7. Victim complaints or reports.

Detect early warning indicators and estimate the possible next stage.

Display the lifecycle visually in the dashboard.

The system should identify warning signs before the victim makes a larger payment.

## Innovation 5: Cross-Domain Fraud Graph

Build a unified graph connecting all simulated financial entities.

Graph nodes:

- Users.

- UPI IDs.

- Accounts.

- Wallets.

- Merchants.

- Borrowers.

- Lenders.

- Synthetic PAN profiles.

- Simulated crypto destinations.

- Fraud alerts.

- Investigations.

Graph edges:

- Sent payment to.

- Received payment from.

- Associated with.

- Applied for loan.

- Received loan.

- Transferred funds to.

- Shared identifier with.

- Flagged in investigation.

Each relationship must include:

- Timestamp.

- Evidence source.

- Confidence.

- Relationship type.

- Investigation status.

Use interactive graph visualizations.

## Innovation 6: Scam Lifecycle Simulator

Build an interactive simulator in the admin dashboard.

Allow administrators to select:

- Task-based scam.

- Merchant mule account.

- Suspicious digital lending.

- Multiple-account money movement.

- Suspicious crypto destination.

- Coordinated account network.

When a scenario starts:

1. Generate synthetic financial events.

2. Update simulated wallet and account activity.

3. Stream events to the dashboard.

4. Trigger the relevant detection engines.

5. Run AI investigations.

6. Generate fraud alerts.

7. Display the money trail.

8. Show how KAVACH detected the behaviour.

Provide controls to start, pause, reset, and replay scenarios.

The simulator must generate consistent and reproducible data.

## Innovation 7: Explainable AI Risk Engine

Create a unified risk scoring engine.

Use a configurable 0–100 score:

- 0–29: Low Risk.

- 30–59: Medium Risk.

- 60–79: High Risk.

- 80–100: Critical Risk.

Calculate scores using weighted evidence from:

- Transaction anomalies.

- Merchant behaviour drift.

- Scam DNA similarity.

- Suspicious graph connections.

- Loan activity.

- Money movement patterns.

- Previous investigation feedback.

Return:

- Risk score.

- Risk category.

- Main contributing factors.

- Supporting evidence.

- Confidence.

- Recommended action.

Do not rely on an LLM alone for numerical fraud scoring.

Use deterministic rules, statistical models, or trained ML models for scoring. Use the LLM to explain results in natural language.

## Innovation 8: Controlled Feedback Intelligence

Allow investigators to label alerts:

- Confirmed suspicious.

- Suspected.

- False positive.

- Requires further investigation.

Store feedback and its supporting evidence.

Use feedback for controlled model evaluation and retraining.

Never automatically treat an unverified allegation as confirmed fraud.

Maintain an audit trail of model versions and feedback changes.

---

# 5. Multi-Agent AI Architecture

Implement an orchestrated multi-agent system using LangGraph or an equivalent framework.

Create the following specialist agents:

### 1. Transaction Analysis Agent

Detects unusual transaction patterns, frequency, amounts, and velocity.

### 2. Merchant Behaviour Agent

Analyzes merchant baselines and behavioural drift.

### 3. Scam DNA Agent

Compares behavioural fingerprints across accounts and entities.

### 4. Money Trail Investigation Agent

Analyzes transaction graphs and suspicious fund movement.

### 5. Digital Loan Fraud Agent

Examines loan applications, disbursements, fees, repayments, and suspicious lending behaviour.

### 6. Crypto Intelligence Agent

Examines simulated transfers to cryptocurrency-related destinations.

### 7. Risk Assessment Agent

Combines evidence and generates explainable risk assessments.

### 8. Investigation Report Agent

Produces structured investigation reports.

### 9. Alert and Response Agent

Sends warnings to the mobile application and creates dashboard alerts.

### Agent orchestration workflow

Transaction event → Detection engines → Specialist agents → Evidence aggregation → Risk assessment → Investigation report → Alert generation.

Agents must exchange structured information rather than simply generating unstructured conversations.

Use JSON schemas for agent outputs.

Each finding must include evidence references, confidence, and uncertainty.

---

# 6. Machine Learning and Detection Technology

Use a hybrid detection architecture.

**Machine learning:**

- Isolation Forest for anomaly detection.

- XGBoost or Random Forest for supervised risk classification when labelled data is available.

- Clustering for behavioural group discovery.

- Time-series analysis for transaction pattern changes.

**Graph intelligence:**

- NetworkX for the prototype.

- Graph-based relationship analysis.

- Community detection.

- Centrality measures.

- Suspicious flow-path analysis.

**LLM intelligence:**

- Investigation summaries.

- Evidence explanations.

- Natural-language queries.

- Agent orchestration.

- Investigator assistance.

- Report generation.

Do not use LLM-generated guesses as verified financial facts.

If the system lacks sufficient evidence, explicitly say so.

---

# 7. Backend and Database Architecture

Use:

- Python.

- FastAPI.

- MongoDB.

- WebSockets.

- REST APIs.

- LangGraph.

- Scikit-learn.

- XGBoost.

- NetworkX.

Use a shared backend for all three applications.

Suggested MongoDB collections:

 1. users

 2. wallets

 3. accounts

 4. transactions

 5. ledger_entries

 6. merchants

 7. borrowers

 8. lenders

 9. loans

10. simulated_pan_profiles

11. crypto_transactions

12. fraud_alerts

13. scam_fingerprints

14. entity_relationships

15. ai_investigations

16. risk_assessments

17. investigation_feedback

18. audit_logs

19. simulation_scenarios

### Critical financial consistency requirements

- Maintain a transaction ledger.

- Update wallet balances atomically.

- Prevent duplicate transactions through idempotency keys.

- Validate balances before simulated transfers.

- Maintain transaction status.

- Record every balance-changing event.

- Prevent race conditions.

- Keep audit logs.

- Use proper indexes and schema validation.

Do not simply change wallet balances without creating corresponding ledger entries.

---

# 8. Security and Access Control

Implement:

- Secure authentication.

- Role-based access control.

- Password hashing.

- API input validation.

- Rate limiting.

- Secure token handling.

- Audit logs.

- Restricted administrator functions.

- Protected investigation records.

- Safe handling of synthetic identity data.

Suggested roles:

- User.

- Merchant.

- Lender.

- Investigator.

- Administrator.

Use separate permissions for each role.

---

# 9. UI/UX Design Requirements

The design must feel like a professional financial intelligence and cybersecurity product.

Use:

- Modern enterprise dashboard design.

- Dark and light themes where appropriate.

- Clean typography.

- Consistent spacing.

- Responsive layouts.

- Professional charts.

- Interactive tables.

- Live status indicators.

- Animated transaction-flow visualizations.

- Interactive network graphs.

- Clear warning states.

Avoid:

- Generic template dashboards.

- Excessive gradients.

- Unnecessary animations.

- Fake metrics.

- Non-functional buttons.

- Placeholder sections pretending to be implemented features.

Every major button must perform a real action.

The three applications must have distinct interfaces while sharing consistent KAVACH branding.

---

# 10. Recommended Technology Stack

| Component | Technology |
| --- | --- |
| Mobile application | Flutter |
| Central dashboard | React + Tailwind CSS |
| Lending platform | React + Tailwind CSS |
| Backend | Python + FastAPI |
| Database | MongoDB |
| Real-time communication | WebSockets |
| Agent orchestration | LangGraph |
| Machine learning | Scikit-learn + XGBoost |
| Graph analytics | NetworkX |
| Graph visualization | Cytoscape.js |
| Charts | Recharts |
| Authentication | JWT-based authentication |
| Deployment | Docker |

Keep the architecture modular and maintainable.

---

# 11. Complete Demonstration Scenario

Create one polished end-to-end hackathon demonstration.

### Starting situation

A grocery merchant has a normal transaction history.

It receives regular small payments from customers.

### Suspicious activity begins

The simulated lending platform generates multiple loan-related transactions to the merchant.

The merchant suddenly experiences:

- Unusual transaction volume.

- Many unrelated incoming accounts.

- Unexpected transaction frequency.

- Large outgoing transfers.

### KAVACH investigation

1. Transaction Analysis Agent detects unusual activity.

2. Merchant Behaviour Agent identifies behavioural drift.

3. Scam DNA Agent compares related account fingerprints.

4. Money Trail Agent identifies suspicious transfer paths.

5. Crypto Intelligence Agent identifies transfers to simulated crypto destinations.

6. Risk Assessment Agent combines the evidence.

7. Investigation Report Agent creates an investigation report.

8. Alert Agent publishes a warning.

### Pre-payment interception

A user opens KAVACH UPI and attempts to pay the suspicious merchant.

Before completing the payment:

- Backend checks the merchant.

- Risk engine retrieves the latest assessment.

- User receives an understandable warning.

- User can cancel or proceed depending on the simulation policy.

### Final dashboard presentation

Show:

- Full transaction timeline.

- Merchant behaviour comparison.

- Scam DNA similarity.

- Interactive money trail.

- Connected account graph.

- Risk score and explanation.

- Agent investigation results.

- Final investigation report.

The demo should clearly communicate the difference between detecting suspicious behaviour and proving criminal activity.

---

# 12. Implementation Instructions

Do not attempt to generate the entire system as one unstructured code dump.

Work in phases.

### Phase 1 — Architecture

- Define the project structure.

- Design database schemas.

- Define API contracts.

- Define entity relationships.

- Define authentication and roles.

### Phase 2 — Backend

- Build FastAPI.

- Connect MongoDB.

- Implement simulated wallets.

- Implement the transaction ledger.

- Implement transaction APIs.

- Implement WebSocket events.

### Phase 3 — Lending Platform

- Build borrower and lender workflows.

- Implement simulated loan transactions.

- Create merchant and account management.

- Add loan monitoring.

### Phase 4 — Fraud Intelligence

- Implement transaction anomaly detection.

- Implement merchant drift.

- Implement Scam DNA.

- Implement graph analysis.

- Implement risk scoring.

- Implement investigation reports.

### Phase 5 — Multi-Agent AI

- Build specialist agents.

- Implement LangGraph orchestration.

- Define structured agent outputs.

- Connect agents to detection evidence.

### Phase 6 — Central Dashboard

- Build overview.

- Build live monitoring.

- Build investigation centre.

- Build money-trail graph.

- Build simulator.

- Build AI agent activity centre.

### Phase 7 — Flutter Application

- Implement authentication.

- Implement simulated wallet.

- Implement QR functionality.

- Implement payment workflow.

- Implement pre-payment fraud warnings.

### Phase 8 — Integration and Testing

- Connect all three applications.

- Verify shared data consistency.

- Test simulated payment flows.

- Test suspicious scenarios.

- Test false-positive scenarios.

- Test high-risk transaction warnings.

- Test role permissions.

- Test database consistency.

### Phase 9 — Hackathon Demo Preparation

- Seed realistic synthetic data.

- Prepare repeatable scenarios.

- Create a one-click demo mode.

- Ensure the dashboard updates live.

- Prepare a complete end-to-end presentation.

---

# 13. Engineering Rules

Follow these rules throughout development:

 1. Never create fake integrations with real banks or UPI providers.

 2. Never use real personal financial data.

 3. Use synthetic identities and financial records.

 4. Never claim a predicted transaction actually occurred.

 5. Never label an entity criminal solely because of an anomaly.

 6. Every alert must have explainable supporting evidence.

 7. Every major feature must be functional.

 8. All three applications must use the same backend.

 9. Use modular, reusable code.

10. Do not hardcode dashboard statistics.

11. Generate dashboard metrics from database records.

12. Include error handling and loading states.

13. Provide API documentation.

14. Include test data and repeatable test scenarios.

15. Do not claim an AI agent or ML model works unless it has actually been implemented.

---

# 14. Expected Deliverables

Produce:

 1. Complete system architecture.

 2. Application folder structures.

 3. MongoDB database schemas.

 4. FastAPI backend.

 5. Flutter KAVACH UPI application.

 6. React KAVACH Digital Lending Platform.

 7. React KAVACH Central Intelligence Dashboard.

 8. AI/ML detection modules.

 9. Multi-agent investigation system.

10. Interactive financial relationship graph.

11. Scam Lifecycle Simulator.

12. Pre-Payment Fraud Interception.

13. Synthetic dataset generator.

14. API documentation.

15. Installation and deployment instructions.

16. End-to-end testing instructions.

17. Hackathon demonstration script.

---

# 15. Final Product Objective

KAVACH should demonstrate a unified intelligence system that does not merely detect suspicious transactions after money has moved.

It should aim to:

- Recognize behavioural fraud patterns.

- Identify potentially connected entities.

- Detect suspicious merchant activity.

- Investigate suspicious money movement.

- Analyze digital lending risks.

- Predict possible next steps in a scam.

- Explain why an activity is suspicious.

- Warn users before simulated payments.

- Help investigators understand complex financial networks.

**Build KAVACH as a complete, integrated, explainable, AI-powered financial fraud detection and prevention ecosystem.**

Start by producing the architecture, folder structure, database design, and implementation roadmap. Then implement each phase systematically, testing the integration before moving forward.

Prioritize functional innovation, technical correctness, explainability, security, and a compelling end-to-end demonstration over superficial feature quantity.