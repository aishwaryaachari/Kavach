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

        # 10. AI Scam Conversation Detector — explainable phrase highlighting
        samples = client.get("/api/conversation/examples").json()["samples"]
        scam_sample = next(s for s in samples if s["id"] == "task_reward")
        benign_sample = next(s for s in samples if s["id"] == "benign")
        r = client.post("/api/conversation/analyze", json={
            "message": scam_sample["message"], "channel": scam_sample["channel"],
        }, headers=headers)
        assert r.status_code == 200, r.text
        analysis = r.json()
        assert analysis["risk_score"] >= 80, f"Expected high scam score, got {analysis['risk_score']}"
        assert analysis["highlights"] and len(analysis["tactics"]) >= 3
        assert all(h["phrase"].lower() in scam_sample["message"].lower() for h in analysis["highlights"])
        assert "1930" in analysis["official_resources"]["cyber_crime_helpline"]

        r = client.post("/api/conversation/analyze", json={
            "message": benign_sample["message"], "channel": benign_sample["channel"],
        }, headers=headers)
        assert r.status_code == 200 and r.json()["risk_score"] < 35, r.text

        # 11. Emergency Financial Protection Mode — pauses simulated outgoing payments
        r = client.post("/api/emergency/activate", json={
            "reason": "Suspected task scam", "duration_minutes": 15,
            "conversation_analysis_id": analysis["analysis_id"],
        }, headers=headers)
        assert r.status_code == 200, r.text
        activated = r.json()
        assert activated["active"] is True
        assert activated["report"]["report_id"].startswith("RPT-")
        assert "1930" in activated["report"]["complaint_text"]
        status = client.get("/api/emergency/status", headers=headers).json()
        assert status["active"] is True and status["paused_outgoing_payments"] is True

        blocked = client.post("/api/transactions/send", json={
            "receiver_upi": "greenleaf@kavach", "amount": 300,
            "idempotency_key": "E2E-EMER-BLOCKED-001",
        }, headers=headers)
        assert blocked.status_code == 423, blocked.text

        r = client.post("/api/emergency/deactivate", json={}, headers=headers)
        assert r.status_code == 200 and r.json()["active"] is False

        resumed = client.post("/api/transactions/send", json={
            "receiver_upi": "greenleaf@kavach", "amount": 300,
            "idempotency_key": "E2E-EMER-RESUMED-001",
        }, headers=headers)
        assert resumed.status_code == 200, resumed.text

        # 12. Global emergency protection pauses simulator scenarios
        r = client.post("/api/emergency/activate", json={"scope": "global", "duration_minutes": 10})
        assert r.status_code == 200, r.text
        sim_blocked = client.post("/api/simulator/merchant_mule_account/start")
        assert sim_blocked.status_code == 423, sim_blocked.text
        client.post("/api/emergency/deactivate", json={})

        # 13. AI Voice Scam Detector — impersonation / OTP phrase highlighting
        voice_samples = client.get("/api/voice/examples").json()["samples"]
        scam_call = next(s for s in voice_samples if s["id"] == "fake_bank_otp")
        legit_call = next(s for s in voice_samples if s["id"] == "legitimate_call")
        r = client.post("/api/voice/analyze-transcript", json={
            "transcript": scam_call["transcript"],
            "caller": scam_call["caller"],
            "duration_seconds": scam_call["duration_seconds"],
        }, headers=headers)
        assert r.status_code == 200, r.text
        voice = r.json()
        assert voice["risk_score"] >= 80, f"Expected critical voice risk, got {voice['risk_score']}"
        assert voice["impersonation_claims"] and voice["otp_requests"]
        assert voice["highlights"] and all(h["timestamp_label"] for h in voice["highlights"])
        assert "1930" in voice["official_resources"]["cyber_crime_helpline"]

        r = client.post("/api/voice/analyze-transcript", json={
            "transcript": legit_call["transcript"], "caller": legit_call["caller"],
        }, headers=headers)
        assert r.status_code == 200 and r.json()["risk_score"] < 35, r.text

        demo_wav = client.get("/api/voice/demo-audio/fake_bank_otp")
        assert demo_wav.status_code == 200 and demo_wav.content[:4] == b"RIFF"
        r = client.post("/api/voice/analyze", files={
            "file": ("call.wav", demo_wav.content, "audio/wav"),
        }, data={
            "transcript": scam_call["transcript"],
            "caller": scam_call["caller"],
        }, headers=headers)
        assert r.status_code == 200, r.text
        audio_result = r.json()
        assert audio_result["audio_metadata"]["duration_seconds"] > 0
        assert audio_result["risk_score"] >= 80

        srt = (
            "1\n00:00:00,000 --> 00:00:03,000\nI am calling from the RBI Bank Fraud Control Department.\n\n"
            "2\n00:00:03,000 --> 00:00:06,000\nPlease read out the OTP you just received.\n"
        )
        r = client.post("/api/voice/analyze", files={
            "file": ("call.srt", srt.encode("utf-8"), "text/plain"),
        }, headers=headers)
        assert r.status_code == 200, r.text
        assert any(h["timestamp_label"] == "00:03" for h in r.json()["highlights"]), r.json()["highlights"]

        # 14. Smart Loan Agreement Analyzer — clause extraction & PDF upload
        agreement_samples = client.get("/api/lending/agreement/examples").json()["samples"]
        predatory = next(s for s in agreement_samples if s["id"] == "predatory_loan")
        regulated = next(s for s in agreement_samples if s["id"] == "regulated_loan")
        r = client.post("/api/lending/agreement/analyze-text", json={
            "text": predatory["text"], "filename": predatory["filename"],
            "app_name": predatory["app_name"],
        }, headers=headers)
        assert r.status_code == 200, r.text
        agr = r.json()
        assert agr["risk_score"] >= 80, f"Expected critical agreement risk, got {agr['risk_score']}"
        assert agr["fields"]["annual_interest_rate_pct"] == 42.0
        assert agr["fields"]["processing_fee_amount"] == 6000.0
        assert len(agr["fields"]["hidden_charges"]) >= 3
        assert len(agr["fields"]["late_payment_penalties"]) >= 1
        assert "READ_CONTACTS" in agr["fields"]["sensitive_permissions"]
        assert agr["fields"]["tenure_days"] == 30
        assert all(h.get("excerpt") and h.get("page") for h in agr["highlights"])
        assert agr["xray"]["risk_score"] >= 60

        sample_pdf = client.get("/api/lending/agreement/sample-file/predatory_loan")
        assert sample_pdf.status_code == 200 and sample_pdf.content[:4] == b"%PDF"
        r = client.post("/api/lending/agreement/analyze", files={
            "file": ("agreement.pdf", sample_pdf.content, "application/pdf"),
        }, headers=headers)
        assert r.status_code == 200, r.text
        assert r.json()["risk_score"] >= 80 and r.json()["pages"] >= 1

        r = client.post("/api/lending/agreement/analyze-text", json={
            "text": regulated["text"], "filename": regulated["filename"],
        }, headers=headers)
        assert r.status_code == 200 and r.json()["risk_score"] < 35, r.text

        # 15. Voice-linked emergency protection report
        r = client.post("/api/emergency/activate", json={
            "scope": "global", "voice_analysis_id": voice["analysis_id"],
            "reason": "Impersonation and OTP request on call",
        }, headers=headers)
        assert r.status_code == 200, r.text
        assert r.json()["report"]["voice_evidence"]["analysis_id"] == voice["analysis_id"]
        assert "1930" in r.json()["report"]["complaint_text"]
        client.post("/api/emergency/deactivate", json={}, headers=headers)

        # 16. Reset back to clean seeded state
        client.post("/api/simulator/reset")

        print(
            f"ALL E2E TESTS PASSED | baseline={base_score} -> demo={interception['risk_score']} "
            f"| xray={xray['risk_score']} | action={interception['recommended_action']}"
        )


if __name__ == "__main__":
    run_tests()
