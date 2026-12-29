from __future__ import annotations

import re
from typing import Any

from app.intelligence.conversation_engine import (
    COMPILED_PATTERNS,
    STRUCTURAL,
    TacticPattern,
    _action_for,
    _category_for,
    _sentence_index_for,
    _split_sentences,
    _verdict_for,
)

VOICE_PATTERNS: list[TacticPattern] = [
    TacticPattern(
        r"\b(i am calling from|this is (?:calling )?from)\b[^.!?\n]{0,70}\b(rbi|reserve bank of india|customer care|relationship manager|fraud control|loan approval desk|income tax department|police|cyber cell|cbi|sebi|npci|bank\s+(?:fraud|official|representative|control|compliance))\b",
        "impersonation", "Fake Bank / Authority Impersonation", 6.0,
        "Caller claims to represent a bank or government authority; hang up and verify via the official helpline.",
    ),
    TacticPattern(
        r"\b(i am|this is)\b[^.!?\n]{0,50}\b(bank official|bank representative|rbi official|relationship manager|customer care executive|fraud control department|compliance officer|loan officer|recovery agent|government official|police officer)\b",
        "impersonation", "Fake Bank / Authority Impersonation", 6.0,
        "Caller claims an official institutional role; hang up and verify via the official helpline.",
    ),
    TacticPattern(
        r"\b(bank official|bank representative|rbi official|relationship manager|customer care executive|fraud control department|compliance officer|loan officer|recovery agent|government official|police officer)\b",
        "impersonation", "Fake Bank / Authority Impersonation", 4.6,
        "Claims an institutional role that scammers commonly use to gain trust over the phone.",
    ),
    TacticPattern(
        r"\b(read out|share|tell me|confirm|enter|provide|dictate|give me)\b[^.!?\n]{0,45}\b(otp|one[- ]time password|verification code|upi pin|atm pin|mpin|cvv|card number|password)\b",
        "credential_phishing", "OTP / PIN Harvesting", 7.5,
        "Directly asks for OTP, UPI PIN, CVV, or password. No legitimate bank or regulator will ever ask for these on a call.",
    ),
    TacticPattern(
        r"\b(otp|one[- ]time password|upi pin|mpin|cvv|card number)\b",
        "credential_phishing", "OTP / PIN / Credential Reference", 3.8,
        "References authentication credentials during a phone call — treat as a critical warning sign.",
    ),
    TacticPattern(
        r"\b(your (?:bank )?account|card|upi)\b[^.!?\n]{0,50}\b(blocked|suspended|frozen|terminated|disabled|debited)\b",
        "fear_threat", "Account Block / Debit Threat", 5.0,
        "Creates panic about account suspension or an unauthorized debit to force immediate compliance.",
    ),
    TacticPattern(
        r"\b(kyc|know your customer|re[- ]?verify|re[- ]?validate|update your (?:kyc|pan|details))\b",
        "credential_phishing", "Fake KYC Re-verification", 4.0,
        "Fake KYC update calls are a common pretext for stealing OTPs and card details.",
    ),
    TacticPattern(
        r"\b(install|download|open)\b[^.!?\n]{0,40}\b(anydesk|teamviewer|quicksupport|screen[- ]?share|remote access|apk|app)\b",
        "credential_phishing", "Remote Access / Malicious App", 6.0,
        "Requests remote device access or sideloading an app to capture credentials and OTPs.",
    ),
    TacticPattern(
        r"\b(stay on the line|do not hang up|don't hang up|keep the call connected|do not disconnect)\b",
        "secrecy", "Preventing Call Termination", 4.5,
        "Keeps you on the line to stop you from calling your bank or verifying independently.",
    ),
    TacticPattern(
        r"\b(processing fee|registration fee|verification fee|unlock fee|refund fee|release charge|advance payment|deposit|transfer)\b[^.!?\n]{0,35}(₹|rs\.?|inr|\d{3,})",
        "payment_request", "Phone-Dictated Payment Demand", 5.0,
        "Demands a payment or deposit over the phone to an unverified destination.",
    ),
    TacticPattern(
        r"\b(refund|cashback|prize|lottery|reward)\b[^.!?\n]{0,45}\b(claim|release|process|verify|activate)\b",
        "fake_reward", "Fake Refund / Prize Lure", 3.6,
        "Uses a promised refund or prize to justify a verification payment or credential request.",
    ),
]

VOICE_COMPILED = [(re.compile(p.regex, re.IGNORECASE), p) for p in VOICE_PATTERNS]

VOICE_FAMILY_LABELS = {
    "impersonation": "Impersonation & Fake Authority",
    "credential_phishing": "OTP / PIN / Credential Harvesting",
    "fear_threat": "Fear & Account Threat",
    "urgency": "Urgency & Time Pressure",
    "payment_request": "Payment or Advance-Fee Demand",
    "fake_reward": "Fake Reward / Refund Lure",
    "secrecy": "Secrecy & Isolating the Victim",
}

NEGATION_BEFORE = re.compile(
    r"(?:^|[.!?,;\n])\s*(?:no|not|never|without|do not|don't|won't|isn't|is not|aren't|are not|no need to)\b[^.!?\n]{0,28}$",
    re.IGNORECASE,
)
NEGATED_FAMILIES = {"credential_phishing", "payment_request", "impersonation", "fear_threat"}

IMPERSONATION_AUTHORITIES = re.compile(
    r"\b(rbi|reserve bank of india|bank official|bank representative|customer care|relationship manager|"
    r"fraud control department|police|cyber cell|cbi|sebi|npci|income tax department|government official|"
    r"recovery agent|loan officer|compliance officer)\b",
    re.IGNORECASE,
)

VOICE_SAFETY_GUIDANCE = [
    "Hang up immediately if anyone asks for an OTP, UPI PIN, CVV, or password — even if they claim to be from your bank or the RBI.",
    "Never install screen-sharing/remote-access apps (AnyDesk, TeamViewer, QuickSupport) at a caller's request.",
    "Call your bank back on the number printed on your card or its official app/website, never a number dictated during the call.",
    "Do not stay on the line to 'verify' and do not transfer a fee to release a refund, prize, or loan.",
    "Preserve the call recording, caller number, UPI IDs, and transaction references as evidence.",
    "Report suspected cyber fraud to the National Cyber Crime Helpline 1930 or at cybercrime.gov.in.",
]

DISCLAIMER = (
    "Explainable offline voice-transcript analysis inside the KAVACH simulation. "
    "It scores suspicious statements from a transcript or uploaded audio sidecar, does not access live telecom calls, "
    "and provides guidance rather than proof of criminal intent."
)

SAMPLE_VOICE_CALLS = [
    {
        "id": "fake_bank_otp",
        "title": "Fake RBI / Bank Representative – OTP Harvesting",
        "caller": "+91-90000-00001 (unverified)",
        "duration_seconds": 42,
        "transcript": (
            "Hello, I am calling from the RBI Bank Fraud Control Department. "
            "Your account will be blocked in 20 minutes due to pending KYC. "
            "Please read out the OTP you just received and share your UPI PIN to verify your identity. "
            "Do not hang up and do not call the bank, this is urgent."
        ),
    },
    {
        "id": "fake_loan_fee",
        "title": "Fake Loan Approval – Advance Processing Fee",
        "caller": "+91-90000-00002 (unverified)",
        "duration_seconds": 36,
        "transcript": (
            "Good afternoon, this is the relationship manager from QuickCash Rapid loan desk. "
            "Your loan of ₹50,000 is approved. Transfer ₹4,999 processing fee to our verification account right now "
            "or the offer will expire in 10 minutes. Please share the OTP to confirm the transfer and keep this confidential."
        ),
    },
    {
        "id": "fake_refund_remote",
        "title": "Fake Refund – Remote Access & Credential Trap",
        "caller": "+91-90000-00003 (unverified)",
        "duration_seconds": 39,
        "transcript": (
            "I am calling from customer care about your pending refund of ₹8,500. "
            "To process your refund we need you to install AnyDesk for remote access and tell me the OTP "
            "and card number shown on your screen. Stay on the line, do not tell anyone about this call."
        ),
    },
    {
        "id": "legitimate_call",
        "title": "Legitimate Bank Call (Control)",
        "caller": "Official Branch Helpline (verified)",
        "duration_seconds": 25,
        "transcript": (
            "Hi Rohan, this is Neha from your bank's local branch calling to confirm your new card delivery address. "
            "No OTP, PIN, or payment is needed for this call. "
            "If you would like to verify my identity, please call the official helpline number printed on your card. Thank you."
        ),
    },
]


def _format_time(seconds: float | None) -> str:
    if seconds is None:
        return "00:00"
    total = max(0, int(seconds))
    return f"{total // 60:02d}:{total % 60:02d}"


def _align_timestamps(
    sentences: list[dict[str, Any]],
    duration_seconds: float | None,
    cues: list[dict[str, Any]] | None,
) -> list[tuple[float | None, float | None]]:
    """Map sentence windows to real subtitle cues or proportional audio time."""
    if cues:
        windows: list[tuple[float | None, float | None]] = []
        for s in sentences:
            needle = re.sub(r"\W+", " ", s["text"].lower()).strip()
            best = None
            best_overlap = 0
            for cue in cues:
                hay = re.sub(r"\W+", " ", str(cue.get("text", "")).lower()).strip()
                words = set(needle.split())
                overlap = len(words.intersection(set(hay.split())))
                if overlap > best_overlap:
                    best_overlap = overlap
                    best = cue
            if best is not None:
                windows.append((float(best["start"]), float(best["end"])))
            else:
                windows.append((None, None))
        return windows

    if not duration_seconds or duration_seconds <= 0:
        return [(None, None) for _ in sentences]

    total_chars = sum(max(1, len(s["text"])) for s in sentences)
    windows = []
    cursor = 0.0
    for s in sentences:
        span = duration_seconds * (max(1, len(s["text"])) / total_chars)
        windows.append((round(cursor, 2), round(cursor + span, 2)))
        cursor += span
    return windows


def analyze_voice_transcript(
    transcript: str,
    caller: str | None = None,
    channel: str = "phone",
    duration_seconds: float | None = None,
    cues: list[dict[str, Any]] | None = None,
    audio_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return an explainable, phrase-highlighted fraud-risk report for a phone call transcript."""
    text = (transcript or "").strip()
    sentences = _split_sentences(text)
    windows = _align_timestamps(sentences, duration_seconds, cues)

    signals: dict[str, list[str]] = {k: [] for k in STRUCTURAL}
    for name, compiled in STRUCTURAL.items():
        for m in compiled.finditer(text):
            val = m.group(0).strip()
            if val and val not in signals[name]:
                signals[name].append(val)

    raw_matches: list[dict[str, Any]] = []
    for compiled, pat in VOICE_COMPILED + COMPILED_PATTERNS:
        for m in compiled.finditer(text):
            phrase = m.group(0).strip()
            if not phrase:
                continue
            if pat.family in NEGATED_FAMILIES and NEGATION_BEFORE.search(text[max(0, m.start() - 45):m.start()]):
                continue
            s_idx = _sentence_index_for(sentences, m.start())
            start_t, end_t = windows[s_idx] if s_idx < len(windows) else (None, None)
            raw_matches.append({
                "phrase": phrase,
                "start": m.start(),
                "end": m.end(),
                "family": pat.family,
                "tactic": pat.tactic,
                "weight": pat.weight + (2.0 if pat.family in {"impersonation", "credential_phishing"} else 0.0),
                "explanation": pat.explanation,
                "sentence_index": s_idx,
                "timestamp_start": start_t,
                "timestamp_end": end_t,
                "timestamp_label": _format_time(start_t) if start_t is not None else None,
            })

    raw_matches.sort(key=lambda x: (-x["weight"], -(x["end"] - x["start"]), x["start"]))
    highlights: list[dict[str, Any]] = []
    accepted: list[tuple[int, int]] = []
    for hit in raw_matches:
        if any(hit["start"] < end and start < hit["end"] for start, end in accepted):
            continue
        accepted.append((hit["start"], hit["end"]))
        highlights.append(hit)
    highlights.sort(key=lambda x: x["start"])

    families = sorted({h["family"] for h in highlights})
    adjusted_weight = sum(
        sum(h["weight"] * (0.75 ** i) for i, h in enumerate(
            sorted([x for x in highlights if x["family"] == fam], key=lambda x: x["weight"], reverse=True)
        ))
        for fam in families
    )
    has = lambda fam: fam in families  # noqa: E731
    structural_bonus = (
        (6 if signals["url"] else 0)
        + (3 if signals["phone_number"] else 0)
        + (2 if signals["amount"] else 0)
        + (5 if signals["deadline"] else 0)
    )
    combo_bonus = (
        (14 if has("impersonation") and has("credential_phishing") else 0)
        + (12 if has("impersonation") and has("payment_request") else 0)
        + (12 if has("fear_threat") and has("urgency") else 0)
        + (10 if has("secrecy") and has("credential_phishing") else 0)
        + (8 if has("fake_reward") and has("payment_request") else 0)
    )
    diversity_bonus = 5 * max(0, len(families) - 1)
    score = int(max(0, min(100, round(adjusted_weight * 3.6 + diversity_bonus + structural_bonus + combo_bonus))))

    impersonation_claims = list(dict.fromkeys(
        m.group(0) for m in IMPERSONATION_AUTHORITIES.finditer(text)
    ))
    otp_requests = [
        h["phrase"] for h in highlights
        if h["family"] == "credential_phishing"
        and re.search(r"\b(otp|pin|cvv|password|code|card number)\b", h["phrase"], re.IGNORECASE)
    ]

    sentence_results: list[dict[str, Any]] = []
    for idx, s in enumerate(sentences):
        s_hits = [h for h in highlights if h["sentence_index"] == s["index"]]
        s_score = int(min(100, round(sum(h["weight"] for h in s_hits) * 4.0)))
        start_t, _ = windows[idx] if idx < len(windows) else (None, None)
        sentence_results.append({
            "index": s["index"],
            "text": s["text"],
            "timestamp_label": _format_time(start_t) if start_t is not None else None,
            "risk_score": s_score,
            "verdict": _category_for(s_score),
            "matched_phrases": [h["phrase"] for h in s_hits],
            "reasons": list(dict.fromkeys(h["explanation"] for h in s_hits)),
        })

    breakdown_map: dict[str, dict[str, Any]] = {}
    for h in highlights:
        entry = breakdown_map.setdefault(
            h["family"],
            {
                "family": h["family"],
                "tactic": VOICE_FAMILY_LABELS.get(h["family"], h["tactic"]),
                "match_count": 0,
                "score_contribution": 0.0,
                "phrases": [],
                "explanation": h["explanation"],
            },
        )
        entry["match_count"] += 1
        entry["score_contribution"] += h["weight"]
        if h["phrase"] not in entry["phrases"]:
            entry["phrases"].append(h["phrase"])
    tactics = sorted(breakdown_map.values(), key=lambda b: -b["score_contribution"])
    for b in tactics:
        b["score_contribution"] = round(b["score_contribution"] * 3.6, 1)

    top_tactics = [b["tactic"] for b in tactics[:3]]
    if score >= 80:
        summary = (
            f"High fraud risk ({score}/100). The caller shows {len(highlights)} suspicious statement(s) across "
            f"{len(families)} tactic(s): {', '.join(top_tactics) or 'impersonation and credential pressure'}. "
            "Hang up, do not share any OTP/PIN, and independently call your bank's official helpline."
        )
    elif score >= 60:
        summary = (
            f"Elevated fraud risk ({score}/100). Detected {', '.join(top_tactics)}. "
            "Verify the caller independently before sharing information or making any payment."
        )
    elif score >= 35:
        summary = (
            f"Treat with caution ({score}/100). {len(highlights)} statement(s) match suspicious call patterns: "
            f"{', '.join(top_tactics)}. Do not share OTP, PIN, or payment details."
        )
    else:
        summary = (
            f"Low fraud signal ({score}/100). No strong impersonation, OTP-harvesting, or payment-pressure "
            "language was detected. Stay alert to any later request for credentials or fees."
        )

    return {
        "model_version": "kavach-voice-explainable-v1.0",
        "channel": channel,
        "caller": caller,
        "duration_seconds": duration_seconds,
        "transcript_length": len(text),
        "risk_score": score,
        "risk_category": _category_for(score),
        "verdict": _verdict_for(score),
        "recommended_action": _action_for(score),
        "summary": summary,
        "highlights": highlights,
        "sentences": sentence_results,
        "tactics": tactics,
        "tactic_families": families,
        "impersonation_claims": impersonation_claims,
        "otp_requests": otp_requests,
        "extracted_signals": signals,
        "audio_metadata": audio_metadata or {},
        "safety_guidance": VOICE_SAFETY_GUIDANCE,
        "official_resources": {
            "cyber_crime_helpline": "1930",
            "portal": "https://cybercrime.gov.in",
            "note": "Official Indian cybercrime reporting channels; KAVACH does not file real complaints.",
        },
        "disclaimer": DISCLAIMER,
    }
