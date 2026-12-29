from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from app.database import db
from app.intelligence.voice_engine import (
    DISCLAIMER,
    SAMPLE_VOICE_CALLS,
    VOICE_SAFETY_GUIDANCE,
    analyze_voice_transcript,
)
from app.models.schemas import VoiceAnalyzeRequest
from app.security import get_optional_user, record_audit_log
from app.services.audio_service import (
    AUDIO_EXTENSIONS,
    MAX_AUDIO_BYTES,
    MAX_TRANSCRIPT_BYTES,
    TRANSCRIPT_EXTENSIONS,
    asr_status,
    inspect_audio,
    make_demo_audio,
    parse_transcript_file,
    transcribe_audio,
)
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/voice", tags=["AI Voice Scam Detector"])


@router.get("/examples")
def list_examples():
    return {
        "samples": SAMPLE_VOICE_CALLS,
        "safety_guidance": VOICE_SAFETY_GUIDANCE,
        "disclaimer": DISCLAIMER,
        **asr_status(),
    }


@router.get("/analyses")
def list_analyses(limit: int = 30):
    items = db.find_many("voice_analyses", sort_by="created_at", limit=limit)
    return {"analyses": items, "count": len(items)}


@router.get("/demo-audio/{sample_id}")
def demo_audio(sample_id: str):
    sample = next((s for s in SAMPLE_VOICE_CALLS if s["id"] == sample_id), None)
    if not sample:
        raise HTTPException(status_code=404, detail="Demo voice sample not found")
    clip = make_demo_audio(duration_seconds=min(12.0, float(sample.get("duration_seconds", 12))))
    return Response(
        content=clip,
        media_type="audio/wav",
        headers={"Content-Disposition": f'attachment; filename="kavach_{sample_id}_demo.wav"'},
    )


async def _save_voice_analysis(
    transcript: str,
    caller: str | None,
    channel: str,
    duration_seconds: float | None,
    cues: list[dict[str, Any]] | None,
    audio_metadata: dict[str, Any] | None,
    actor: str | None,
    actor_role: str,
    source_filename: str | None = None,
) -> dict[str, Any]:
    result = analyze_voice_transcript(
        transcript,
        caller=caller,
        channel=channel,
        duration_seconds=duration_seconds,
        cues=cues,
        audio_metadata=audio_metadata,
    )
    now = datetime.now(timezone.utc).isoformat()
    analysis_id = f"VOI-{secrets.token_hex(4).upper()}"
    doc = {
        "analysis_id": analysis_id,
        "source_filename": source_filename,
        "transcript_excerpt": transcript[:500],
        "analyzed_by": actor or "anonymous",
        **result,
        "created_at": now,
    }
    db.insert_one("voice_analyses", doc)
    record_audit_log(
        actor or "anonymous",
        actor_role,
        "voice_call_analyzed",
        "voice_analysis",
        analysis_id,
        {
            "channel": channel,
            "risk_score": result["risk_score"],
            "impersonation_claims": result["impersonation_claims"][:5],
            "otp_request_count": len(result["otp_requests"]),
        },
    )

    if result["risk_score"] >= 60:
        alert_id = f"ALT-{secrets.token_hex(4).upper()}"
        alert_doc = {
            "alert_id": alert_id,
            "entity_id": caller or "voice_call_channel",
            "title": f"Voice scam detected: {result['verdict']}",
            "risk_score": result["risk_score"],
            "risk_category": result["risk_category"],
            "severity": "critical" if result["risk_score"] >= 80 else "high",
            "status": "open",
            "source": "voice_analysis",
            "analysis_id": analysis_id,
            "evidence": [h["phrase"] for h in result["highlights"][:5]] or [result["summary"]],
            "recommended_action": result["recommended_action"],
            "created_at": now,
        }
        db.insert_one("fraud_alerts", alert_doc)
        await ws_manager.broadcast("fraud_alert", alert_doc)

    await ws_manager.broadcast("voice_analysis", doc)
    return doc


@router.post("/analyze-transcript")
async def analyze_voice_text(
    req: VoiceAnalyzeRequest,
    user: dict | None = Depends(get_optional_user),
):
    return await _save_voice_analysis(
        transcript=req.transcript,
        caller=req.caller,
        channel=req.channel,
        duration_seconds=req.duration_seconds,
        cues=None,
        audio_metadata={"source": "transcript_only"},
        actor=user.get("user_id") if user else None,
        actor_role=user.get("role", "anonymous") if user else "anonymous",
    )


@router.post("/analyze")
async def analyze_voice_upload(
    file: UploadFile | None = File(default=None),
    transcript: str | None = Form(default=None),
    caller: str | None = Form(default=None),
    channel: str = Form(default="phone"),
    user: dict | None = Depends(get_optional_user),
):
    """
    Upload a recorded conversation/audio sample plus an optional transcript or SRT/VTT sidecar.
    The audio is inspected locally for real acoustic metadata; suspicious statements in the
    transcript are highlighted with timestamps, impersonation claims, and OTP requests.
    """
    cues: list[dict[str, Any]] | None = None
    audio_metadata: dict[str, Any] | None = None
    audio_bytes = b""
    transcript_text = (transcript or "").strip()
    source_filename = file.filename if file else None

    if file is not None:
        ext = "." + (file.filename or "").rsplit(".", 1)[-1].lower() if "." in (file.filename or "") else ""
        data = await file.read()
        if ext in AUDIO_EXTENSIONS:
            if len(data) > MAX_AUDIO_BYTES:
                raise HTTPException(status_code=413, detail="Audio file exceeds the 20 MB limit")
            audio_bytes = data
            audio_metadata = inspect_audio(data, file.filename or "upload.audio")
            if not audio_metadata.get("audio_valid"):
                raise HTTPException(status_code=400, detail=audio_metadata.get("note", "Invalid audio file"))
        elif ext in TRANSCRIPT_EXTENSIONS:
            if len(data) > MAX_TRANSCRIPT_BYTES:
                raise HTTPException(status_code=413, detail="Transcript file exceeds the 2 MB limit")
            parsed, cues = parse_transcript_file(data, file.filename or "transcript.txt")
            if not transcript_text:
                transcript_text = parsed
        else:
            raise HTTPException(
                status_code=400,
                detail="Unsupported file type. Upload an audio recording or a .txt/.srt/.vtt transcript.",
            )

    if not transcript_text and audio_metadata is not None:
        transcript_text, asr_error = transcribe_audio(audio_bytes, source_filename or "upload.audio")
        if asr_error:
            raise HTTPException(status_code=422, detail=asr_error)

    if len(transcript_text.strip()) < 8:
        raise HTTPException(
            status_code=422,
            detail="Provide a transcript (pasted text or .txt/.srt/.vtt upload) to analyse suspicious statements.",
        )

    duration_seconds = (audio_metadata or {}).get("duration_seconds")
    if cues and duration_seconds is None:
        duration_seconds = max(c["end"] for c in cues)

    return await _save_voice_analysis(
        transcript=transcript_text,
        caller=caller,
        channel=channel,
        duration_seconds=duration_seconds,
        cues=cues,
        audio_metadata=audio_metadata or {"source": "transcript_upload"},
        actor=user.get("user_id") if user else None,
        actor_role=user.get("role", "anonymous") if user else "anonymous",
        source_filename=source_filename,
    )
