from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class TacticPattern:
    regex: str
    family: str
    tactic: str
    weight: float
    explanation: str


# Explainable, offline scam-conversation intelligence rules.
# Every hit maps back to the exact phrase in the user's message.
PATTERNS: list[TacticPattern] = [
    # --- Urgency & time pressure (psychological manipulation) ---
    TacticPattern(r"\burgent(ly)?\b", "urgency", "Urgency & Time Pressure", 2.0,
                  "Urgency language is used to rush you into acting before you can verify."),
    TacticPattern(r"\b(act|respond|reply|pay|transfer|send|verify)\s+(now|immediately|right away|asap|today)\b",
                  "urgency", "Urgency & Time Pressure", 3.2,
                  "Demands an immediate action, leaving no time to check the claim."),
    TacticPattern(r"\bimmediately\b|\bright now\b|\basap\b", "urgency", "Urgency & Time Pressure", 2.2,
                  "Pressures you to act without pausing to verify."),
    TacticPattern(r"\bwithin\s+\d+\s*(sec|secs|seconds|min|mins|minutes|hr|hrs|hours|days)\b",
                  "urgency", "Urgency & Time Pressure", 3.8,
                  "Artificial countdown/deadline is a classic scam pressure tactic."),
    TacticPattern(r"\b(last chance|final chance|time is running out|expires?\s+(today|tonight|soon|in\s+\d+)|limited time|only\s+\d+\s+(slots?|minutes?|hours?))\b",
                  "urgency", "Urgency & Time Pressure", 3.0,
                  "Scarcity or expiry claim designed to trigger panic."),
    TacticPattern(r"\b(before\s+midnight|by\s+(end of\s+)?today|tonight\s+only)\b",
                  "urgency", "Urgency & Time Pressure", 2.4,
                  "Tight deadline to discourage independent verification."),
    TacticPattern(r"\b(account|card|upi|number)\s+(will be|is being|has been)?\s*(blocked|suspended|frozen|disabled|terminated)\b",
                  "fear_threat", "Fear & Threat", 4.0,
                  "Threatens account suspension to make you comply without checking with your bank."),
    TacticPattern(r"\b(legal action|police complaint|fir|arrest|penalty|fine of|blacklist(ed)?|lose your money)\b",
                  "fear_threat", "Fear & Threat", 3.0,
                  "Uses fear of legal or financial consequences as leverage."),

    # --- Fake rewards & task/investment lures ---
    TacticPattern(r"\bcongratulations\b|\byou have won\b|\byou won\b|\bwinner\b",
                  "fake_reward", "Fake Rewards & Prizes", 2.8,
                  "Unsolicited prize/winner announcement is a common bait."),
    TacticPattern(r"\b(cash prize|lucky draw|lottery|jackpot|free gift|bonus|reward(?:s)?|cashback offer)\b",
                  "fake_reward", "Fake Rewards & Prizes", 2.4,
                  "Promises an unexpected monetary benefit to lower your guard."),
    TacticPattern(r"\bclaim your\b|\bto claim\b|\bcollect your\b|\bredeem your\b",
                  "fake_reward", "Fake Rewards & Prizes", 2.2,
                  "Asks you to take an extra step to 'claim' the promised benefit."),
    TacticPattern(r"\b(guaranteed|100%|assured)\s+(returns?|profit|earnings?|income|bonus)\b",
                  "fake_reward", "Fake Investment Returns", 3.8,
                  "Guaranteed high returns are a hallmark of investment fraud."),
    TacticPattern(r"\b(double your money|earn\s+₹?\d+\s*(per|daily|a day)|daily income|passive income|part[- ]?time job|work from home)\b",
                  "fake_reward", "Fake Task / Job Lure", 3.2,
                  "Promises easy money for tasks or investments."),
    TacticPattern(r"\b(task|like and subscribe|give a review|rate the app|vip task|level[- ]?\d+|commission)\b",
                  "fake_reward", "Fake Task / Job Lure", 2.6,
                  "Task-based scam ladder: small initial payouts followed by larger 'unlock' deposits."),
    TacticPattern(r"\b(invest now|investment opportunity|book your slot|join our (vip|premium) group)\b",
                  "fake_reward", "Fake Investment Returns", 2.8,
                  "Pushes an unverified investment or paid group."),

    # --- Payment requests & fee extraction ---
    TacticPattern(r"\b(send|transfer|deposit|pay)\s*(?:me\s*)?(?:₹|rs\.?|inr|\d+)",
                  "payment_request", "Direct Payment Request", 3.4,
                  "Explicit request to move money to an unverified recipient."),
    TacticPattern(r"\bsend\s+(money|funds|amount|cash|payment)\b",
                  "payment_request", "Direct Payment Request", 3.2,
                  "Explicit request to transfer funds."),
    TacticPattern(r"\b(processing fee|registration fee|unlock fee|verification fee|security deposit|refundable deposit|activation charge|service charge|advance payment|deposit\s+₹?\d*)\b",
                  "payment_request", "Advance-Fee / Deposit Demand", 3.6,
                  "Demands an upfront fee before releasing a prize, loan, or task payout."),
    TacticPattern(r"\b(pay now|pay to claim|pay for verification|confirm by paying|pay the fee|transfer to (the |this |below )?(upi|account|number))\b",
                  "payment_request", "Advance-Fee / Deposit Demand", 3.6,
                  "Payment is framed as mandatory to unlock or verify a benefit."),
    TacticPattern(r"\b(scan (this|the|a)?\s*qr|qr code|upi id|upi handle|@kavach|@ok[A-Za-z0-9]+|@ybl|@paytm|@apl)\b",
                  "payment_request", "UPI / QR Collection Request", 2.8,
                  "Requests payment via a UPI ID or QR code, bypassing secure verification."),
    TacticPattern(r"\b(gpay|google pay|phonepe|paytm|upi)\b",
                  "payment_request", "UPI / QR Collection Request", 1.4,
                  "Mentions a payment app/UPI rail to route the transfer."),

    # --- Credential / OTP harvesting & malicious links ---
    TacticPattern(r"\b(otp|one[- ]time password|verification code|cvv|card number|upi pin|atm pin|mpin|password)\b",
                  "credential_phishing", "OTP / PIN / Credential Harvesting", 4.2,
                  "Requests or references sensitive authentication credentials that no legitimate party should ask for."),
    TacticPattern(r"\b(share|send|enter|provide|type|tell|confirm|verify)\b[^.!?\n]{0,40}\b(otp|pin|cvv|password|code)\b",
                  "credential_phishing", "OTP / PIN / Credential Harvesting", 4.8,
                  "Directly attempts to obtain OTP, PIN, or password from you."),
    TacticPattern(r"\b(click (the |this )?link|install (this |the )?app|download (the |this )?apk|screen share|remote access|anydesk|teamviewer|allow access)\b",
                  "credential_phishing", "Malicious Link / Remote Access", 4.0,
                  "Asks you to open a link, sideload an APK, or grant remote device access."),
    TacticPattern(r"\b(kyc|know your customer|re[- ]?verify|re[- ]?validate)\b",
                  "credential_phishing", "Fake KYC Verification", 2.8,
                  "Fake KYC/re-verification drives are used to steal credentials."),

    # --- Impersonation & authority bias ---
    TacticPattern(r"\b(rbi|reserve bank of india|npci|income tax department|customs|police|cyber cell|cbi|sebi|government scheme|pm scheme|bank official|customer care|manager|relationship manager|authorized agent)\b",
                  "impersonation", "Impersonation of Authority", 3.0,
                  "Claims authority or institutional backing to appear trustworthy."),
    TacticPattern(r"\b(i am calling from|this is from|official message from|on behalf of)\b",
                  "impersonation", "Impersonation of Authority", 2.4,
                  "Asserts an official identity that must be independently verified."),
    TacticPattern(r"\b(trust me|genuine|100% legit|verified company|registered company|no risk|safe and secure)\b",
                  "impersonation", "False Trust Reassurance", 2.0,
                  "Reassurance language used to suppress suspicion."),

    # --- Secrecy & isolation ---
    TacticPattern(r"\b(do not tell anyone|don't tell anyone|keep (this |it )?(secret|confidential)|do not inform|don't inform|only you should know|between us|hide this from)\b",
                  "secrecy", "Secrecy & Isolation", 4.2,
                  "Isolates you from friends, family, or bank staff who could warn you."),
    TacticPattern(r"\b(do not call the bank|don't call the bank|do not report|don't report|no need to verify|skip verification)\b",
                  "secrecy", "Preventing Verification", 4.4,
                  "Explicitly discourages verification with your bank or the police."),
]

COMPILED_PATTERNS = [
    (re.compile(p.regex, re.IGNORECASE), p)
    for p in PATTERNS
]

STRUCTURAL = {
    "upi_id": re.compile(r"\b[A-Za-z0-9._\-]{2,}@[A-Za-z0-9]{2,}\b"),
    "url": re.compile(r"(?:https?://|www\.)[^\s<>\"']+|(?<!\w)[a-z0-9\-]+\.(?:bit\.ly|tinyurl\.com|t\.co|shorturl\.at|xyz|top|click|link)(?:/[^\s]*)?", re.IGNORECASE),
    "phone_number": re.compile(r"(?<!\d)(?:\+91[\-\s]?)?[6-9]\d{9}(?!\d)"),
    "amount": re.compile(r"(?:₹|rs\.?\s*|inr\s*)\s*\d[\d,.]*", re.IGNORECASE),
    "deadline": re.compile(r"\b\d+\s*(?:sec|secs|seconds|min|mins|minutes|hr|hrs|hours)\b", re.IGNORECASE),
    "otp_like_code": re.compile(r"(?<!\d)\d{4,6}(?!\d)"),
}

SHORTENER_HOSTS = ("bit.ly", "tinyurl", "t.co", "shorturl", "cutt.ly", "rb.gy", "is.gd")

TACTIC_LABELS = {
    "urgency": "Urgency & Time Pressure",
    "fear_threat": "Fear & Threat",
    "fake_reward": "Fake Rewards / Investment / Task Lure",
    "payment_request": "Payment or Advance-Fee Request",
    "credential_phishing": "OTP / PIN / Link Harvesting",
    "impersonation": "Impersonation & False Authority",
    "secrecy": "Secrecy & Isolation",
}

SAMPLE_MESSAGES = [
    {
        "id": "task_reward",
        "title": "Task / Lucky Draw Reward Scam",
        "channel": "whatsapp",
        "message": (
            "Congratulations! You have won ₹25,000 cash prize in Kavach Lucky Draw. "
            "Complete 3 quick tasks and send ₹499 processing fee to rewards.pay@kavach UPI "
            "within 10 minutes to claim your reward. Do not tell anyone, this is confidential."
        ),
    },
    {
        "id": "bank_kyc_otp",
        "title": "Fake Bank KYC / OTP Phishing (SMS)",
        "channel": "sms",
        "message": (
            "URGENT from RBI Bank Official: Your account will be blocked in 30 minutes due to pending KYC. "
            "Click the link https://bit.ly/kyc-verify-now and share OTP and UPI PIN with customer care "
            "on 9876543210 to avoid suspension. Do not call the bank."
        ),
    },
    {
        "id": "vip_investment",
        "title": "VIP Investment / Impersonation (Telegram)",
        "channel": "telegram",
        "message": (
            "I am calling from a registered company. Join our VIP group for guaranteed 100% returns — "
            "double your money in 7 days. Invest now by transferring ₹15,000 to vip.fund@kavach. "
            "Trust me, 100% legit and no risk. Keep this secret to avoid tax delays."
        ),
    },
    {
        "id": "benign",
        "title": "Legitimate Message (Control)",
        "channel": "whatsapp",
        "message": (
            "Hi Rohan, I picked up the groceries from Sharma Mart for ₹640. "
            "Let me know when you are free tomorrow and I will hand them over."
        ),
    },
]

SAFETY_GUIDANCE = [
    "Do not pay any fee, deposit, or 'unlock' charge to claim a prize or investment return.",
    "Never share OTP, UPI PIN, CVV, or passwords with anyone — including someone claiming to be bank staff.",
    "Do not click shortened links or install APKs/screen-sharing apps sent in messages.",
    "Independently verify by calling your bank's official helpline or visiting its branch/app.",
    "Preserve the message, UPI ID, links, and transaction references as evidence.",
    "Report suspected cyber fraud to the National Cyber Crime Helpline 1930 or at cybercrime.gov.in.",
]

DISCLAIMER = (
    "Explainable rule-based conversation analysis inside the KAVACH simulation. "
    "It provides guidance, not a guaranteed determination of fraud, and does not access real messaging platforms."
)


def _split_sentences(text: str) -> list[dict[str, Any]]:
    sentences: list[dict[str, Any]] = []
    for idx, match in enumerate(re.finditer(r"[^.!?\n]+(?:[.!?]+|\n|$)", text)):
        raw = match.group(0)
        if raw.strip():
            sentences.append({
                "index": idx,
                "text": raw.strip(),
                "start": match.start(),
                "end": match.end(),
            })
    if not sentences and text.strip():
        sentences.append({"index": 0, "text": text.strip(), "start": 0, "end": len(text)})
    return sentences


def _sentence_index_for(sentences: list[dict[str, Any]], pos: int) -> int:
    for s in sentences:
        if s["start"] <= pos < s["end"]:
            return s["index"]
    return sentences[-1]["index"] if sentences else 0


def _category_for(score: int) -> str:
    if score >= 80:
        return "Critical Risk"
    if score >= 60:
        return "High Risk"
    if score >= 35:
        return "Medium Risk"
    return "Low Risk"


def _verdict_for(score: int) -> str:
    if score >= 80:
        return "Likely Scam — Do Not Pay or Share Details"
    if score >= 60:
        return "Highly Suspicious — Stop and Verify"
    if score >= 35:
        return "Caution — Multiple Suspicious Signals"
    return "No Strong Scam Indicators Detected"


def _action_for(score: int) -> str:
    if score >= 80:
        return "do_not_pay"
    if score >= 60:
        return "hold_and_verify"
    if score >= 35:
        return "review_carefully"
    return "proceed_with_normal_caution"


def analyze_conversation(
    message: str,
    channel: str = "whatsapp",
    sender: str | None = None,
) -> dict[str, Any]:
    """Return an explainable, phrase-highlighted scam risk analysis."""
    text = (message or "").strip()
    sentences = _split_sentences(text)

    # Structural signals (links, UPI IDs, phone numbers, amounts, deadlines, codes)
    signals: dict[str, list[str]] = {k: [] for k in STRUCTURAL}
    for name, compiled in STRUCTURAL.items():
        for m in compiled.finditer(text):
            val = m.group(0).strip()
            if val and val not in signals[name]:
                signals[name].append(val)
    shortener_links = [
        u for u in signals["url"]
        if any(host in u.lower() for host in SHORTENER_HOSTS)
    ]

    raw_matches: list[dict[str, Any]] = []
    for compiled, pat in COMPILED_PATTERNS:
        for m in compiled.finditer(text):
            phrase = m.group(0).strip()
            if not phrase:
                continue
            raw_matches.append({
                "phrase": phrase,
                "start": m.start(),
                "end": m.end(),
                "family": pat.family,
                "tactic": pat.tactic,
                "weight": pat.weight,
                "explanation": pat.explanation,
                "sentence_index": _sentence_index_for(sentences, m.start()),
            })

    # Structural indicators become explainable highlights too (full UPI IDs, links, deadlines).
    structural_meta = {
        "upi_id": ("payment_request", "UPI / QR Collection Request", 3.0,
                   "Contains a UPI ID that could be used to collect funds; verify the recipient independently."),
        "url": ("credential_phishing", "Malicious Link / Remote Access", 5.4,
                "Contains a web link — shortened or unfamiliar links are commonly used for phishing."),
        "phone_number": ("impersonation", "Unverified Contact Number", 2.0,
                         "Contains an unverified contact number; do not call numbers sent in unsolicited messages."),
        "amount": ("payment_request", "Monetary Amount Mentioned", 1.5,
                   "Specifies a monetary amount; confirm any payment demand through official channels."),
        "deadline": ("urgency", "Urgency & Time Pressure", 2.5,
                     "Specifies a short countdown to pressure you into acting quickly."),
        "otp_like_code": ("credential_phishing", "OTP / PIN / Credential Harvesting", 2.5,
                          "Contains a short numeric code that may be an OTP or PIN request."),
    }
    for name, vals in signals.items():
        family, tactic, weight, explanation = structural_meta[name]
        if name == "url":
            explanation = (
                "Shortened URL hides the real destination — a common phishing technique."
                if any(v in shortener_links for v in vals)
                else "Contains a web link; verify the destination before opening."
            )
        for val in vals:
            pos = text.find(val)
            if pos < 0:
                continue
            raw_matches.append({
                "phrase": val,
                "start": pos,
                "end": pos + len(val),
                "family": family,
                "tactic": tactic,
                "weight": weight,
                "explanation": explanation,
                "sentence_index": _sentence_index_for(sentences, pos),
            })

    # Deduplicate overlapping spans: strongest, then longest match wins.
    raw_matches.sort(key=lambda x: (-x["weight"], -(x["end"] - x["start"]), x["start"]))
    highlights: list[dict[str, Any]] = []
    accepted_spans: list[tuple[int, int]] = []
    for hit in raw_matches:
        if any(hit["start"] < end and start < hit["end"] for start, end in accepted_spans):
            continue
        accepted_spans.append((hit["start"], hit["end"]))
        highlights.append(hit)
    highlights.sort(key=lambda x: x["start"])

    # OTP-like codes often appear as plain 6-digit numbers; only count when no explicit code phrase was flagged.
    if any(h["family"] == "credential_phishing" for h in highlights):
        signals["otp_like_code"] = []

    families_present = sorted({h["family"] for h in highlights})
    weight_sum = sum(h["weight"] for h in highlights)
    # Diminishing returns for repeated phrases of the same tactic
    family_counts: dict[str, int] = {}
    for h in highlights:
        family_counts[h["family"]] = family_counts.get(h["family"], 0) + 1
    adjusted_weight = sum(
        sum(h["weight"] * (0.75 ** i) for i, h in enumerate(
            sorted([x for x in highlights if x["family"] == fam], key=lambda x: x["weight"], reverse=True)
        ))
        for fam in families_present
    )

    structural_bonus = (
        (8 if signals["upi_id"] else 0)
        + (11 if shortener_links else 6 if signals["url"] else 0)
        + (3 if signals["phone_number"] else 0)
        + (2 if signals["amount"] else 0)
        + (5 if signals["deadline"] else 0)
        + (4 if signals["otp_like_code"] else 0)
    )
    has = lambda fam: fam in families_present  # noqa: E731
    combo_bonus = (
        (12 if has("urgency") and has("payment_request") else 0)
        + (12 if has("fake_reward") and has("payment_request") else 0)
        + (10 if has("credential_phishing") and has("impersonation") else 0)
        + (10 if has("secrecy") and has("payment_request") else 0)
        + (8 if has("fear_threat") and has("urgency") else 0)
    )
    diversity_bonus = 5 * max(0, len(families_present) - 1)

    score = int(max(0, min(100, round(adjusted_weight * 4.4 + diversity_bonus + structural_bonus + combo_bonus))))
    risk_category = _category_for(score)

    # Sentence-level explainability
    sentence_results: list[dict[str, Any]] = []
    for s in sentences:
        s_hits = [h for h in highlights if h["sentence_index"] == s["index"]]
        s_lower = s["text"].lower()
        s_signals = sum(
            1 for vals in signals.values()
            if any(v.lower() in s_lower for v in vals)
        )
        s_score = int(min(100, round(sum(h["weight"] for h in s_hits) * 5.0 + s_signals * 3)))
        sentence_results.append({
            "index": s["index"],
            "text": s["text"],
            "risk_score": s_score,
            "verdict": _category_for(s_score),
            "matched_phrases": [h["phrase"] for h in s_hits],
            "reasons": list(dict.fromkeys(h["explanation"] for h in s_hits)),
        })

    # Tactic breakdown
    breakdown_map: dict[str, dict[str, Any]] = {}
    for h in highlights:
        entry = breakdown_map.setdefault(
            h["family"],
            {
                "family": h["family"],
                "tactic": TACTIC_LABELS.get(h["family"], h["tactic"]),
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
    breakdown = sorted(
        breakdown_map.values(),
        key=lambda b: -b["score_contribution"],
    )
    for b in breakdown:
        b["score_contribution"] = round(b["score_contribution"] * 4.4, 1)

    # Summary in plain language
    top_tactics = [b["tactic"] for b in breakdown[:3]]
    if score >= 60:
        summary = (
            f"High scam likelihood ({score}/100). Detected {len(highlights)} suspicious phrases across "
            f"{len(families_present)} manipulation tactic(s): {', '.join(top_tactics) or 'payment pressure'}. "
            "Do not send money, share OTP/PIN, or click links from this conversation."
        )
    elif score >= 35:
        summary = (
            f"Treat with caution ({score}/100). {len(highlights)} phrase(s) match known scam patterns: "
            f"{', '.join(top_tactics)}. Verify the sender through an official channel before acting."
        )
    else:
        summary = (
            f"Low scam signal ({score}/100). No strong manipulation, fee demand, or credential-harvesting "
            "language was found. Stay alert to requests for OTP, PIN, or upfront payment."
        )

    return {
        "model_version": "kavach-conversation-explainable-v1.0",
        "channel": channel,
        "sender": sender,
        "message_length": len(text),
        "risk_score": score,
        "risk_category": risk_category,
        "verdict": _verdict_for(score),
        "recommended_action": _action_for(score),
        "summary": summary,
        "highlights": [
            {k: v for k, v in h.items() if k != "weight"} | {"weight": h["weight"]}
            for h in highlights
        ],
        "sentences": sentence_results,
        "tactics": breakdown,
        "tactic_families": families_present,
        "extracted_signals": signals,
        "suspect_upi_ids": signals["upi_id"],
        "safety_guidance": SAFETY_GUIDANCE,
        "official_resources": {
            "cyber_crime_helpline": "1930",
            "portal": "https://cybercrime.gov.in",
            "note": "Official Indian cybercrime reporting channels; KAVACH does not file real complaints.",
        },
        "disclaimer": DISCLAIMER,
    }
