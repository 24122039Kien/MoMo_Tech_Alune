"""HỢP ĐỒNG CHUNG giữa ML, Backend và Frontend (implementation_plan.md mục 3).

Quy tắc:
- Tiền luôn là số nguyên VND (`Money`). Không dùng float cho tiền.
- Thời gian là ISO 8601, múi giờ Asia/Ho_Chi_Minh.
- Sửa file này = sửa hợp đồng: báo cả nhóm, sinh lại web/lib/openapi.json trong cùng PR.
"""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_serializer

from alune import observability

Money = int
Tier = Literal["T0", "T1", "T2"]


# ---------- Meta ----------
class HealthResponse(BaseModel):
    ok: bool
    version: str
    ml_impl: Literal["stub", "real"]


# ---------- Persona, ví, giao dịch ----------
class Persona(BaseModel):
    persona_id: str
    user_id: str
    display_name: str
    avatar: str | None = None
    story_vi: str
    suggested_questions: list[str] = Field(default_factory=list)


class Transaction(BaseModel):
    tx_id: str
    ts: datetime
    amount: Money  # dương = tiền vào, âm = tiền ra
    category: str
    counterparty: str
    counterparty_type: Literal["employer", "family", "merchant", "biller", "p2p", "piggy"]
    note: str | None = None


# ---------- Evidence: đơn vị của "proof" ----------
class Evidence(BaseModel):
    evidence_id: str  # ổn định, không sinh ngẫu nhiên
    kind: Literal["feature", "transactions", "calculation", "model_factor", "scam_signal"]
    label_vi: str
    value: float | int | str | None = None
    unit: str | None = None
    tx_ids: list[str] = Field(default_factory=list)
    detail: dict[str, Any] = Field(default_factory=dict)


# ---------- ML (mục 3.3) ----------
class FeatureValue(BaseModel):
    name: str
    label_vi: str
    value: float
    unit: str | None = None
    controllable: bool = False
    tx_ids: list[str] = Field(default_factory=list)
    evidence_id: str


class Factor(BaseModel):
    feature: str
    label_vi: str
    direction: Literal["+", "-"]
    impact: float
    sentence_vi: str
    evidence_id: str


class CreditResult(BaseModel):
    tier: Tier
    pd: float = Field(ge=0, le=1)
    scorecard_points: int
    model_version: str
    factors: list[Factor] = Field(default_factory=list)


class Reason(BaseModel):
    text_vi: str
    evidence_id: str | None = None


class Decision(BaseModel):
    status: Literal["approve", "counter_offer", "save_first"]
    tier: Tier
    max_limit: Money
    allowed_tenors: list[int] = Field(default_factory=list)
    min_down_payment: Money = 0
    reasons: list[Reason] = Field(default_factory=list)


class WhatIfChange(BaseModel):
    feature: str
    label_vi: str
    from_value: float
    to_value: float
    action_vi: str


class WhatIfPath(BaseModel):
    changes: list[WhatIfChange]
    weeks_needed: int
    resulting_tier: Tier
    resulting_pd: float = Field(ge=0, le=1)


# ---------- Plan calculator (mục 3.4) ----------
class CashflowMonth(BaseModel):
    month: str  # "2026-12"
    income_min: Money
    essentials_avg: Money
    payment: Money
    leftover: Money


class PlanOption(BaseModel):
    option_id: str
    type: Literal["pay_now", "snpl", "installment", "wait"]
    title_vi: str
    monthly_payment: Money
    months: int
    total_cost: Money
    fee: Money = 0
    down_payment: Money = 0
    affordable: bool
    payment_to_min_income: float
    cashflow: list[CashflowMonth] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)


class PlanRequest(BaseModel):
    amount: Money = Field(gt=0)
    item: str


class PlanResponse(BaseModel):
    decision: Decision
    options: list[PlanOption]


# ---------- Chat (mục 3.7) ----------
class ChatRequest(BaseModel):
    conversation_id: str | None = None
    message: str = Field(min_length=1, max_length=2000)


class AnswerBlock(BaseModel):
    text: str
    evidence_ids: list[str] = Field(default_factory=list)


class Recommendation(BaseModel):
    type: Literal["installment", "pay_now", "snpl", "wait", "block_transfer", "info"]
    title_vi: str
    option_id: str | None = None


class Card(BaseModel):
    type: Literal["credit_readiness", "plan_compare", "scam_alert", "tx_list", "what_if"]
    data: dict[str, Any] = Field(default_factory=dict)


class ChatMeta(BaseModel):
    claims_total: int = 0
    claims_grounded: int = 0
    # json_schema_extra: a field serializer would otherwise drop the default from the API
    # contract (web/lib/openapi.json)
    regenerated: bool = Field(default=False, json_schema_extra={"default": False})
    fallback: bool = False
    tools_called: list[str] = Field(default_factory=list)
    latency_ms: int = Field(default=0, json_schema_extra={"default": 0})

    # Technical fields are for engineers: blanked in a public prod answer
    @field_serializer("regenerated")
    def _public_regenerated(self, value: bool) -> bool:
        return value and observability.show_debug.get()

    @field_serializer("tools_called")
    def _public_tools(self, value: list[str]) -> list[str]:
        return value if observability.show_debug.get() else []

    @field_serializer("latency_ms")
    def _public_latency(self, value: int) -> int:
        return value if observability.show_debug.get() else 0


class ChatResponse(BaseModel):
    conversation_id: str
    answer_blocks: list[AnswerBlock]
    recommendation: Recommendation | None = None
    alternatives: list[PlanOption] = Field(default_factory=list)
    cards: list[Card] = Field(default_factory=list)
    evidence: dict[str, Evidence] = Field(default_factory=dict)
    meta: ChatMeta = Field(default_factory=ChatMeta)


# ---------- Scam Guard (mục 3.8) ----------
ScamType = Literal[
    "advance_fee_loan",
    "job_scam",
    "fake_shop",
    "impersonation_authority",
    "phishing_link",
    "other",
    "none",
]


class ScamCheckRequest(BaseModel):
    text: str | None = Field(default=None, max_length=5000)
    recipient_account: str | None = None
    recipient_name: str | None = None
    amount: Money | None = None


class ScamSignal(BaseModel):
    source: Literal["rule", "llm"]
    code: str
    quote: str  # phải là chuỗi con nguyên văn của input
    reason_vi: str


class SafeAlternative(BaseModel):
    type: Literal["open_plan", "call_hotline", "ask_family"]
    title_vi: str


class ScamResult(BaseModel):
    check_id: str
    risk: Literal["low", "medium", "high"]
    score: float = Field(ge=0, le=1)
    scam_type: ScamType
    signals: list[ScamSignal] = Field(default_factory=list)
    advice_vi: str
    safe_alternatives: list[SafeAlternative] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)


class TransferRequest(BaseModel):
    recipient_account: str
    recipient_name: str
    amount: Money = Field(gt=0)
    note: str | None = None
    scam_check_id: str | None = None
    confirmed_after_warning: bool = False
