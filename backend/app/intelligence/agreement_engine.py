from __future__ import annotations

import io
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.models.schemas import LoanXRayRequest
from app.services.lending_service import SENSITIVE_PERMISSIONS, run_loan_app_xray

MAX_PDF_BYTES = 25 * 1024 * 1024
MAX_PAGES = 80

AGREEMENT_DISCLAIMER = (
    "Explainable offline extraction from text-based PDF, DOCX, or TXT loan agreements inside the KAVACH simulation. "
    "Extracted clauses and risk indicators are for review and do not constitute legal advice or proof of fraud."
)

AGREEMENT_GUIDANCE = [
    "Compare the advertised loan amount with the net amount actually credited to your account before accepting.",
    "Demand a standardized Key Fact Statement (KFS) showing APR, all fees, and the full repayment schedule.",
    "Question any upfront fee demanded before disbursement or 'unlock' charge to release funds.",
    "Review late-payment penalties and check whether the app requests contacts, SMS, or call-log access.",
    "Verify the lender's regulatory registration on the RBI official website before sharing documents.",
    "Report suspected predatory or fraudulent lending to the Reserve Bank's grievance portal or 1930 for cyber fraud.",
]

FIELD_RULES: dict[str, dict[str, Any]] = {
    "interest_rate": {
        "label": "Actual Interest Rate",
        "category": "interest_rate",
        "patterns": [
            r"(?:rate of interest|interest rate|annual percentage rate|apr)\b[^.\n;]{0,60}?\d+(?:\.\d+)?\s*%",
            r"\d+(?:\.\d+)?\s*%\s*(?:per annum|p\.a\.|annual(?:ly)?|flat|reducing balance)",
        ],
        "risk_level": "medium",
        "explanation": "Effective interest/APR disclosed in the agreement; compare against the advertised rate and compute the annualized cost including fees.",
    },
    "processing_fee": {
        "label": "Processing Fee",
        "category": "processing_fee",
        "patterns": [
            r"(?:processing|origination|application|sanction|disbursement|file)\s+fee\b[^.\n;]{0,70}",
            r"(?:₹|rs\.?|inr)\s*\d[\d,.]*\s*(?:towards|as)?\s*(?:processing|application)\s+fee",
        ],
        "risk_level": "medium",
        "explanation": "Upfront fee that reduces the amount actually disbursed and raises the effective APR.",
    },
    "repayment_amount": {
        "label": "Repayment Amount",
        "category": "repayment_amount",
        "patterns": [
            r"(?:total (?:amount )?(?:payable|repayment|cost)|amount to be repaid|total repayment|repayment amount)\b[^.\n;]{0,70}",
            r"(?:emi|monthly instal?ment)\b[^.\n;]{0,70}",
        ],
        "risk_level": "medium",
        "explanation": "Total obligation over the tenure; check that EMI × instalments plus upfront fees matches this figure.",
    },
    "loan_duration": {
        "label": "Loan Duration / Tenure",
        "category": "loan_duration",
        "patterns": [
            r"(?:tenure|loan term|repayment period|duration|repay(?:able)? (?:in|within))\b[^.\n;]{0,60}\d+\s*(?:days?|weeks?|months?|years?)",
            r"\b\d+\s*(?:days?|months?|years?)\s*(?:tenure|term|repayment period)",
        ],
        "risk_level": "low",
        "explanation": "Short tenures magnify annualized fees and penalties; verify the exact due dates.",
    },
}

HIDDEN_CHARGE_PATTERNS = [
    (r"convenience\s+fee[^.\n;]{0,60}", "Convenience Fee"),
    (r"documentation\s+(?:charge|fee)[^.\n;]{0,60}", "Documentation Charges"),
    (r"verification\s+(?:charge|fee)[^.\n;]{0,60}", "Verification Fee"),
    (r"platform\s+(?:charge|fee)[^.\n;]{0,60}", "Platform Fee"),
    (r"(?:service|processing|handling|administrative)\s+charge[^.\n;]{0,60}", "Service / Handling Charge"),
    (r"(?:annual|membership|subscription|membership renewal)\s+fee[^.\n;]{0,60}", "Membership / Annual Fee"),
    (r"(?:unlock|release|activation)\s+(?:fee|charge)[^.\n;]{0,60}", "Unlock / Release Charge"),
    (r"(?:goods and services tax|gst)\b[^.\n;]{0,60}", "Tax / GST Component"),
    (r"(?:prepayment|foreclosure|early closure)\s+(?:charge|fee|penalty)[^.\n;]{0,60}", "Foreclosure Charge"),
    (r"(?:bounce|failed payment|transaction decline)\s+(?:charge|fee|penalty)[^.\n;]{0,60}", "Bounce / Failed Payment Charge"),
    (r"(?:insurance\s+premium|add[- ]?on\s+insurance)[^.\n;]{0,60}", "Insurance Add-on"),
]

LATE_PENALTY_PATTERNS = [
    r"(?:late\s+payment|overdue|default|penal)\s+(?:interest|charge|fee|penalty)[^.\n;]{0,70}",
    r"(?:penalty|penal charge)\b[^.\n;]{0,70}(?:late|overdue|delay|default|per day|per month)",
    r"₹\s*\d[\d,.]*\s*(?:per day|per month|for each missed|late fee)",
    r"\d+(?:\.\d+)?\s*%\s*(?:per day|per month|p\.m\.)\b[^.\n;]{0,60}(?:late|overdue|penal|default)?",
]

PERMISSION_PATTERNS = [
    (r"\b(READ_CONTACTS|READ_SMS|READ_CALL_LOG|ACCESS_FINE_LOCATION|READ_EXTERNAL_STORAGE|CAMERA_BACKGROUND|INSTALLED_APPS|CAMERA_KYC|NOTIFICATIONS|RECORD_AUDIO|READ_PHONE_STATE)\b", None),
    (r"(?:access to|read|view|collect)\s+(?:your\s+)?(?:contacts|contact list|sms|text messages|call logs|call history|location|gallery|photos|device storage|camera|microphone|installed apps|notifications)", "natural_language"),
]

AMOUNT_PATTERNS = {
    "advertised_amount": [
        r"(?:advertised|sanctioned|applied|requested|approved)\s+(?:loan\s+)?amount\b[^.\n;]{0,60}",
        r"(?:loan amount|principal amount)\b[^.\n;]{0,60}",
    ],
    "disbursed_amount": [
        r"(?:disbursed|credited|net disbursal|amount disbursed)\b[^.\n;]{0,70}",
    ],
}

SAMPLE_AGREEMENTS = [
    {
        "id": "predatory_loan",
        "title": "Predatory Instant Loan Agreement (High Risk)",
        "filename": "quickcash_rapid_loan_agreement.txt",
        "app_name": "QuickCash Rapid",
        "text": (
            "INSTANT LOAN AGREEMENT — QuickCash Rapid (Unverified Lending App)\n"
            "1. Loan Sanctioned Amount: ₹40,000. Advertised loan amount: ₹40,000.\n"
            "2. Net Amount Disbursed: ₹32,000 after upfront deductions.\n"
            "3. Rate of Interest: 42% per annum on reducing balance basis.\n"
            "4. Processing Fee: 15% of the sanctioned amount (₹6,000), deducted before disbursement.\n"
            "5. Convenience Fee: ₹1,499 and Documentation Charge: ₹499.\n"
            "6. Verification Fee: ₹499 payable to release the loan amount.\n"
            "7. Loan Tenure: 30 days. Total Repayment Amount: ₹42,800 (EMI ₹42,800).\n"
            "8. Late Payment Penalty: 2% per day on overdue amounts, plus ₹250 bounce charge for failed payment.\n"
            "9. Prepayment penalty: 5% foreclosure charge if repaid before tenure.\n"
            "10. App Permissions Requested: READ_CONTACTS, READ_SMS, READ_CALL_LOG, ACCESS_FINE_LOCATION, READ_EXTERNAL_STORAGE.\n"
            "11. The borrower authorizes access to contacts and SMS to recover dues.\n"
            "12. No Key Fact Statement (KFS) is attached and no privacy policy is available.\n"
        ),
    },
    {
        "id": "regulated_loan",
        "title": "Regulated NBFC Loan Agreement (Control)",
        "filename": "trustfin_nbfc_agreement.txt",
        "app_name": "TrustFin NBFC",
        "text": (
            "LOAN AGREEMENT — TrustFin Finance (RBI Registered NBFC)\n"
            "1. Sanctioned loan amount: ₹50,000. Net amount disbursed: ₹49,500.\n"
            "2. Rate of Interest: 12.5% per annum, calculated on reducing balance.\n"
            "3. Processing Fee: 1% (₹500), disclosed in the Key Fact Statement (KFS).\n"
            "4. Loan Tenure: 180 days. Total Repayment Amount: ₹53,110 across 6 equal monthly EMIs.\n"
            "5. Repayment schedule is attached with exact due dates and a 3-day grace period.\n"
            "6. Late payment interest: 1% per month on overdue instalments, subject to RBI guidelines.\n"
            "7. Privacy policy is available at the official website; app permissions requested: NOTIFICATIONS only.\n"
            "8. Regulatory registration details and grievance redressal contact are provided in Annexure B.\n"
        ),
    },
]


def extract_agreement_text(filename: str, data: bytes) -> tuple[str, list[str], dict[str, Any]]:
    ext = Path(filename or "").suffix.lower()
    meta: dict[str, Any] = {"filename": filename, "extension": ext or None, "size_bytes": len(data)}
    pages: list[str] = []

    if ext == ".pdf":
        if len(data) > MAX_PDF_BYTES:
            raise ValueError("PDF exceeds the 25 MB limit")
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(data))
            meta["page_count"] = len(reader.pages)
            for page in reader.pages[:MAX_PAGES]:
                pages.append(page.extract_text() or "")
        except Exception as exc:
            raise ValueError(f"Could not read PDF: {exc}") from exc
        text = "\n".join(pages).strip()
        if len(text) < 20:
            raise ValueError("This PDF contains no extractable text (it may be a scanned image). Upload a text-based PDF, DOCX, or TXT agreement.")
    elif ext in {".txt", ".md"}:
        text = data.decode("utf-8", errors="replace").strip()
        pages = [text]
    elif ext == ".docx":
        try:
            from docx import Document

            doc = Document(io.BytesIO(data))
            parts = [p.text for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    parts.append(" | ".join(cell.text.strip() for cell in row.cells))
            text = "\n".join(parts).strip()
        except Exception as exc:
            raise ValueError(f"Could not read DOCX: {exc}") from exc
        pages = [text]
    else:
        raise ValueError("Unsupported file type. Upload a text-based .pdf, .docx, .txt, or .md loan agreement.")

    if len(text) < 20:
        raise ValueError("Agreement text is too short to analyze.")
    meta["page_count"] = len(pages) or 1
    meta["text_length"] = len(text)
    return text, pages, meta


def _page_at(pages: list[str], offset: int, cumulative: list[int]) -> int:
    for idx, end in enumerate(cumulative):
        if offset < end:
            return idx + 1
    return max(1, len(pages))


def _snippet(text: str, start: int, end: int, radius: int = 75) -> str:
    lo = max(0, start - radius)
    hi = min(len(text), end + radius)
    return re.sub(r"\s+", " ", text[lo:hi]).strip()


def _first_amount(text: str) -> float | None:
    m = re.search(r"(?:₹|rs\.?\s*|inr\s*)\s*(\d[\d,]*(?:\.\d+)?)", text, re.IGNORECASE)
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", ""))
    except ValueError:
        return None


def _percent_value(text: str) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s*%", text)
    return float(m.group(1)) if m else None


def _extract_numbered_field(
    text: str,
    patterns: list[str],
) -> tuple[str | None, float | None, float | None]:
    for pattern in patterns:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            phrase = re.sub(r"\s+", " ", m.group(0)).strip()
            return phrase, _first_amount(phrase), _percent_value(phrase)
    return None, None, None


def analyze_agreement(
    text: str,
    filename: str = "agreement.txt",
    app_name: str | None = None,
    lender_id: str | None = None,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract and highlight key loan clauses, then extend the Digital Loan App X-Ray."""
    clean_text = re.sub(r"[ \t]+", " ", (text or "").strip())
    pages = [clean_text]
    cumulative = [len(clean_text)]
    highlights: list[dict[str, Any]] = []

    def add_highlight(
        label: str,
        category: str,
        match: re.Match[str],
        risk_level: str,
        explanation: str,
    ) -> dict[str, Any]:
        entry = {
            "label": label,
            "category": category,
            "phrase": re.sub(r"\s+", " ", match.group(0)).strip(),
            "excerpt": _snippet(clean_text, match.start(), match.end()),
            "page": _page_at(pages, match.start(), cumulative),
            "risk_level": risk_level,
            "explanation": explanation,
        }
        highlights.append(entry)
        return entry

    fields: dict[str, Any] = {}
    for key, rule in FIELD_RULES.items():
        found = None
        for pattern in rule["patterns"]:
            m = re.search(pattern, clean_text, re.IGNORECASE)
            if m:
                found = add_highlight(
                    rule["label"], rule["category"], m,
                    rule["risk_level"], rule["explanation"],
                )
                break
        fields[key] = found
        if key == "interest_rate":
            fields["annual_interest_rate_pct"] = _percent_value(found["phrase"]) if found else None
        elif key == "processing_fee":
            fields["processing_fee_amount"] = _first_amount(found["phrase"]) if found else None
            fields["processing_fee_pct"] = _percent_value(found["phrase"]) if found else None
        elif key == "repayment_amount":
            fields["repayment_amount_value"] = _first_amount(found["phrase"]) if found else None
        elif key == "loan_duration":
            dm = re.search(r"(\d+)\s*(days?|weeks?|months?|years?)", found["phrase"], re.IGNORECASE) if found else None
            if dm:
                qty, unit = int(dm.group(1)), dm.group(2).lower()
                multiplier = {"day": 1, "week": 7, "month": 30, "year": 365}
                fields["tenure_days"] = qty * next((v for k, v in multiplier.items() if unit.startswith(k)), 30)

    advertised_phrase, advertised_amount, _ = _extract_numbered_field(clean_text, AMOUNT_PATTERNS["advertised_amount"])
    disbursed_phrase, disbursed_amount, _ = _extract_numbered_field(clean_text, AMOUNT_PATTERNS["disbursed_amount"])
    if advertised_amount is None:
        advertised_amount = _first_amount(clean_text)
    if disbursed_amount is None:
        disbursed_amount = advertised_amount
    fields["advertised_amount"] = advertised_amount
    fields["disbursed_amount"] = disbursed_amount
    if advertised_phrase or disbursed_phrase:
        fields["amount_comparison"] = {
            "advertised": advertised_amount,
            "disbursed": disbursed_amount,
            "deduction": round(max(0.0, (advertised_amount or 0) - (disbursed_amount or 0)), 2),
        }

    hidden_charges: list[dict[str, Any]] = []
    seen_charges: set[str] = set()
    for pattern, label in HIDDEN_CHARGE_PATTERNS:
        for m in re.finditer(pattern, clean_text, re.IGNORECASE):
            phrase = re.sub(r"\s+", " ", m.group(0)).strip()
            key = label.lower()
            if key in seen_charges:
                continue
            seen_charges.add(key)
            entry = add_highlight(
                label, "hidden_charges", m, "high",
                "Additional charge disclosed in the agreement; verify whether it was included in the advertised cost and KFS.",
            )
            entry["amount"] = _first_amount(phrase)
            entry["percent"] = _percent_value(phrase)
            hidden_charges.append(entry)
    fields["hidden_charges"] = hidden_charges

    penalties: list[dict[str, Any]] = []
    for pattern in LATE_PENALTY_PATTERNS:
        for m in re.finditer(pattern, clean_text, re.IGNORECASE):
            phrase = re.sub(r"\s+", " ", m.group(0)).strip()
            if any(p["phrase"].lower() == phrase.lower() for p in penalties):
                continue
            entry = add_highlight(
                "Late-Payment Penalty", "late_payment_penalties", m, "high",
                "Penalty clause for delayed or failed instalments; check daily rates and grace period carefully.",
            )
            entry["percent"] = _percent_value(phrase)
            entry["amount"] = _first_amount(phrase)
            penalties.append(entry)
    fields["late_payment_penalties"] = penalties

    lower = clean_text.lower()
    permissions: list[dict[str, Any]] = []
    for pattern, source in PERMISSION_PATTERNS:
        for m in re.finditer(pattern, clean_text, re.IGNORECASE):
            value = m.group(0) if source is None else re.sub(r"\s+", " ", m.group(0)).strip()
            canonical = value.upper() if source is None else value
            if any(p["permission"].lower() == canonical.lower() for p in permissions):
                continue
            sensitive = source is not None or canonical in SENSITIVE_PERMISSIONS
            entry = add_highlight(
                canonical, "permissions_requested", m,
                "high" if sensitive else "low",
                "App permission disclosed in the agreement; sensitive device access can expose contacts, SMS, and OTPs."
                if sensitive else "Standard non-sensitive app permission.",
            )
            entry["permission"] = canonical
            entry["sensitive"] = sensitive
            permissions.append(entry)
    fields["permissions_requested"] = permissions
    fields["sensitive_permissions"] = [p["permission"] for p in permissions if p["sensitive"]]

    stated_apr = fields.get("annual_interest_rate_pct") or 24.0
    fee_from_text = fields.get("processing_fee_amount")
    fee_pct = fields.get("processing_fee_pct")
    adv = float(advertised_amount or 50000.0)
    disb = float(disbursed_amount or adv)
    fee = float(fee_from_text if fee_from_text is not None else (adv * fee_pct / 100.0 if fee_pct else max(0.0, adv - disb)))
    tenure_days = int(fields.get("tenure_days") or 90)

    resolved_name = app_name or (
        "QuickCash Rapid" if "quickcash" in lower else
        "TrustFin NBFC" if "trustfin" in lower else
        Path(filename or "Uploaded Agreement").stem.replace("_", " ").title()
    )
    kfs_disclosed = bool(re.search(r"\b(key fact statement|kfs)\b", lower))
    privacy_present = bool(re.search(r"\bprivacy policy\b", lower))
    regulated_claim = bool(re.search(r"\b(rbi registered|reserve bank of india|regulated (?:nbfc|entity)|registration number)\b", lower))
    terms_clear = bool(re.search(r"\b(repayment schedule|grace period|equal monthly emis)\b", lower))

    xray_req = LoanXRayRequest(
        lender_id=lender_id,
        app_name=resolved_name,
        regulated_entity=regulated_claim,
        disclosed_permissions=fields["sensitive_permissions"],
        privacy_policy_present=privacy_present,
        kfs_disclosed=kfs_disclosed,
        advertised_apr=stated_apr,
        advertised_amount=adv,
        disbursed_amount=disb,
        processing_fee=fee,
        tenure_days=tenure_days,
        repayment_terms_clear=terms_clear,
    )
    xray = run_loan_app_xray(xray_req)

    agreement_penalty = (
        min(16, len(hidden_charges) * 4)
        + min(14, len(penalties) * 7)
        + (8 if any(p.get("percent") and p["percent"] >= 1.0 and "per day" in p["phrase"].lower() for p in penalties) else 0)
    )
    score = min(100, int(xray["risk_score"] + agreement_penalty))
    category = (
        "Critical Risk" if score >= 80 else
        "High Risk" if score >= 60 else
        "Medium Risk" if score >= 30 else "Low Risk"
    )
    indicators = list(xray["indicators"])
    if hidden_charges:
        indicators.append({
            "factor": "Hidden / Additional Charges in Agreement",
            "severity": "high" if len(hidden_charges) >= 3 else "medium",
            "weight": min(16, len(hidden_charges) * 4),
            "evidence": "Found " + ", ".join(c["label"] for c in hidden_charges[:6]) + ".",
        })
    if penalties:
        indicators.append({
            "factor": "Late-Payment / Default Penalties",
            "severity": "high",
            "weight": min(14, len(penalties) * 7),
            "evidence": "Found " + str(len(penalties)) + " penalty clause(s): " + penalties[0]["phrase"][:140],
        })

    recommendation = (
        "Do not sign or pay any upfront fee until the lender's registration, KFS, and full fee schedule are independently verified."
        if score >= 80 else
        "Flag for investigator review; multiple undisclosed-fee or predatory-lending clauses were extracted."
        if score >= 60 else
        "Review the highlighted clauses and confirm the effective cost with the lender before signing."
        if score >= 30 else
        "Disclosures appear broadly transparent; retain the agreement and verify the lender's registration."
    )

    summary = (
        f"Extracted {len(highlights)} clause(s) from {filename or 'the agreement'} "
        f"({meta.get('page_count', 1) if meta else 1} page(s)). "
        f"Interest: {fields['annual_interest_rate_pct'] if fields['annual_interest_rate_pct'] is not None else 'not found'}% p.a.; "
        f"processing fee: ₹{fee:,.0f}; hidden charges: {len(hidden_charges)}; "
        f"late-payment penalty clauses: {len(penalties)}; sensitive permissions: {len(fields['sensitive_permissions'])}. "
        f"Overall fraud-risk score: {score}/100 ({category})."
    )

    return {
        "model_version": "kavach-agreement-explainable-v1.0",
        "filename": filename,
        "app_name": resolved_name,
        "lender_id": lender_id,
        "pages": meta.get("page_count", 1) if meta else 1,
        "text_length": len(clean_text),
        "risk_score": score,
        "risk_category": category,
        "verdict": recommendation,
        "summary": summary,
        "recommendation": recommendation,
        "fields": fields,
        "highlights": highlights,
        "indicators": indicators,
        "xray": xray,
        "safety_guidance": AGREEMENT_GUIDANCE,
        "disclaimer": AGREEMENT_DISCLAIMER,
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
    }
