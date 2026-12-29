from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field


RoleType = Literal["user", "merchant", "lender", "investigator", "admin"]
RiskCategory = Literal["Low Risk", "Medium Risk", "High Risk", "Critical Risk"]
PolicyAction = Literal["allow", "warn", "hold", "reject"]
FeedbackLabel = Literal[
    "confirmed_suspicious",
    "suspected",
    "false_positive",
    "needs_investigation",
]


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=4, max_length=120)
    password: str = Field(min_length=6, max_length=128)
    role: RoleType = "user"
    upi_handle: str | None = None
    initial_balance: float = Field(default=50000.0, ge=0.0, le=10_000_000.0)


class LoginRequest(BaseModel):
    email: str
    password: str


class PrecheckRequest(BaseModel):
    receiver_upi: str
    amount: float = Field(gt=0.0)
    note: str = ""
    sender_upi: str | None = None


class SendTransactionRequest(BaseModel):
    receiver_upi: str
    amount: float = Field(gt=0.0)
    idempotency_key: str = Field(min_length=4, max_length=100)
    note: str = ""
    category: str = "peer_transfer"
    confirm_high_risk: bool = False
    sender_upi: str | None = None


class ReportSuspiciousRequest(BaseModel):
    target_upi: str
    reason: str = Field(min_length=5, max_length=500)
    evidence_txn_ids: list[str] = Field(default_factory=list)


class BorrowerCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str
    phone_synthetic: str = "9000000000"
    monthly_income: float = Field(gt=0.0)
    pan_id: str | None = None


class LenderCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    regulated_entity: bool = False
    rbi_reg_synthetic: str | None = None
    advertised_apr: float = Field(ge=0.0, le=200.0)
    processing_fee_pct: float = Field(ge=0.0, le=50.0)
    kfs_disclosed: bool = True
    privacy_policy_url: str = ""
    disclosed_permissions: list[str] = Field(default_factory=list)
    repayment_clarity_score: int = Field(default=80, ge=0, le=100)


class LoanApplyRequest(BaseModel):
    borrower_id: str
    lender_id: str
    advertised_amount: float = Field(gt=0.0)
    tenure_days: int = Field(default=90, ge=7, le=3650)
    purpose: str = "Working capital"


class LoanRepayRequest(BaseModel):
    amount: float = Field(gt=0.0)
    destination_upi: str | None = None


class LoanXRayRequest(BaseModel):
    lender_id: str | None = None
    app_name: str = "QuickCash Rapid"
    regulated_entity: bool = False
    disclosed_permissions: list[str] = Field(default_factory=list)
    privacy_policy_present: bool = False
    kfs_disclosed: bool = False
    advertised_apr: float = 24.0
    effective_apr: float | None = None
    advertised_amount: float = 50000.0
    disbursed_amount: float = 34000.0
    processing_fee: float = 12000.0
    tenure_days: int = 30
    repayment_terms_clear: bool = False


class InvestigationCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    entity_id: str
    summary: str = ""
    priority: Literal["low", "medium", "high", "critical"] = "high"


class InvestigationUpdateRequest(BaseModel):
    status: Literal["open", "in_review", "confirmed", "suspected", "unverified", "false_positive", "closed"] | None = None
    note: str | None = None
    priority: Literal["low", "medium", "high", "critical"] | None = None


class FeedbackSubmitRequest(BaseModel):
    alert_id: str
    label: FeedbackLabel
    evidence_notes: str = Field(min_length=3, max_length=1000)


class PolicyUpdateRequest(BaseModel):
    warn_threshold: int = Field(ge=10, le=90)
    hold_threshold: int = Field(ge=20, le=95)
    reject_threshold: int = Field(ge=50, le=100)


ConversationChannel = Literal["whatsapp", "sms", "telegram", "other"]
EmergencyScope = Literal["user", "global"]


class ConversationAnalyzeRequest(BaseModel):
    message: str = Field(min_length=8, max_length=12000)
    channel: ConversationChannel = "whatsapp"
    sender: str | None = None


class EmergencyActivateRequest(BaseModel):
    reason: str = Field(default="Suspected fraud or coercion — temporary safety freeze", max_length=500)
    duration_minutes: int = Field(default=30, ge=5, le=120)
    scope: EmergencyScope = "user"
    user_id: str | None = None
    upi_id: str | None = None
    conversation_analysis_id: str | None = None
    voice_analysis_id: str | None = None
    target_upi: str | None = None
    note: str | None = None


class EmergencyDeactivateRequest(BaseModel):
    session_id: str | None = None
    user_id: str | None = None
    upi_id: str | None = None


class EmergencyReportRequest(BaseModel):
    session_id: str | None = None
    user_id: str | None = None
    upi_id: str | None = None
    target_upi: str | None = None
    conversation_analysis_id: str | None = None
    voice_analysis_id: str | None = None
    reason: str | None = None
    note: str | None = None


class VoiceAnalyzeRequest(BaseModel):
    transcript: str = Field(min_length=8, max_length=30000)
    caller: str | None = None
    channel: str = "phone"
    duration_seconds: float | None = Field(default=None, ge=0.0, le=14400.0)


class AgreementAnalyzeTextRequest(BaseModel):
    text: str = Field(min_length=20, max_length=100000)
    filename: str = "pasted-agreement.txt"
    app_name: str | None = None
    lender_id: str | None = None


class RiskAssessmentResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    assessment_id: str
    entity_id: str
    risk_score: int = Field(ge=0, le=100)
    risk_category: RiskCategory
    confidence: float = Field(ge=0.0, le=1.0)
    recommended_action: PolicyAction
    contributing_factors: list[dict[str, Any]]
    evidence: list[str]
    explanation: str
    model_version: str
    timestamp: str
