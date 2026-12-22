from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient
from app.main import app


def run_tests() -> None:
    with TestClient(app) as client:
        # 1. Health check
        r = client.get("/health")
        assert r.status_code == 200 and r.json()["status"] == "ok", r.text

        # 2. Reset simulation to clean baseline
        r = client.post("/api/simulator/reset")
        assert r.status_code == 200, r.text

        # 3. Login as Rohan
        r = client.post("/api/auth/login", json={"email": "rohan@kavach.sim", "password": "kavach123"})
        assert r.status_code == 200, r.text
        token = r.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 4. Baseline precheck on Sharma Fresh Mart (should be Low Risk)
        r = client.post("/api/transactions/precheck", json={"receiver_upi": "sharma.mart@kavach", "amount": 400})
        assert r.status_code == 200, r.text
        base_score = r.json()["risk_score"]
        assert base_score < 45, f"Expected low baseline score, got {base_score}"

        # 5. Digital Loan App X-Ray on QuickCash Rapid
        r = client.post("/api/lending/xray", json={"lender_id": "LND-002", "advertised_amount": 40000, "tenure_days": 30})
        assert r.status_code == 200, r.text
        xray = r.json()
        assert xray["risk_score"] >= 60, f"Expected high X-Ray risk, got {xray['risk_score']}"

        # 6. Run flagship hackathon demo (merchant mule + crypto + 9-agent pipeline)
        r = client.post("/api/simulator/demo")
        assert r.status_code == 200, r.text
        demo = r.json()
        assert demo["events_generated"] >= 7
        assert demo["investigation"]["risk_score"] >= 75

        # 7. Pre-payment interception should now flag sharma.mart@kavach!
        r = client.post("/api/transactions/precheck", json={"receiver_upi": "sharma.mart@kavach", "amount": 15000})
        assert r.status_code == 200, r.text
        interception = r.json()
        assert interception["risk_score"] >= 75, f"Expected critical/high risk, got {interception['risk_score']}"
        assert interception["warning_title"] is not None

        # 8. Idempotent transfer test (to GreenLeaf Pharmacy)
        payload = {
            "receiver_upi": "greenleaf@kavach",
            "amount": 500,
            "idempotency_key": "E2E-IDEM-001",
            "note": "Medicine test",
        }
        r1 = client.post("/api/transactions/send", json=payload, headers=headers)
        r2 = client.post("/api/transactions/send", json=payload, headers=headers)
        assert r1.status_code == 200 and r2.status_code == 200
        assert r2.json()["duplicate"] is True

        # 9. Graph + money trail + lifecycle endpoints
        assert client.get("/api/intelligence/graph").status_code == 200
        trail = client.get("/api/intelligence/money-trail/sharma.mart@kavach").json()
        assert len(trail["observed_paths"]) >= 1
        assert client.get("/api/intelligence/lifecycle").status_code == 200
        assert client.get("/api/agents/status").json()["total_investigations"] >= 1

        # 10. Reset back to clean seeded state
        client.post("/api/simulator/reset")

        print(
            f"ALL E2E TESTS PASSED | baseline={base_score} -> demo={interception['risk_score']} "
            f"| xray={xray['risk_score']} | action={interception['recommended_action']}"
        )


if __name__ == "__main__":
    run_tests()
