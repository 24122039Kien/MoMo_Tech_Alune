"""SHARED CONTRACT between ML, Backend, and Frontend (implementation_plan.md section 3).

Rules:
- Money is always an integer in VND (`Money`). Never use float for money.
- Timestamps are ISO 8601, Asia/Ho_Chi_Minh timezone.
- Editing this file = editing the contract: notify the team and regenerate
  web/lib/openapi.json in the same PR.
"""

from datetime import date, datetime
from datetime import date as Day
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, model_validator

from alune import observability
from alune.sanitize import CleanNote, CleanText

Money = int
Tier = Literal["T0", "T1", "T2"]


class Model(BaseModel):
    """Base of every contract model.

    A field with a default is always in a response (FastAPI sends defaults), so the OpenAPI
    of responses lists it as required: the web's generated types then match what arrives
    (web/lib/types.gen.ts), instead of marking `meta`, `cards`... as possibly undefined.
    """

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)


# ---------- Meta ----------
class HealthResponse(Model):
    ok: bool
    version: str
    ml_impl: Literal["stub", "real"]
    # "Today" of the demo wallet (DEMO_TODAY): web compares against its NEXT_PUBLIC_DEMO_TODAY
    demo_today: Day


# ---------- Persona, wallet, transactions ----------
class Persona(Model):
    persona_id: str
    user_id: str
    display_name: str
    avatar: str | None = None
    story_vi: str
    suggested_questions: list[str] = Field(default_factory=list)


class Transaction(Model):
    tx_id: str
    ts: datetime
    amount: Money  # positive = money in, negative = money out
    category: str
    counterparty: str
    counterparty_type: Literal["employer", "family", "merchant", "biller", "p2p", "piggy"]
    note: str | None = None
    cash: bool = False  # manual cash entry: does not deduct from wallet balance


# ---------- Evidence: unit of "proof" ----------
class Evidence(Model):
    evidence_id: str  # stable, not randomly generated
    kind: Literal["feature", "transactions", "calculation", "model_factor", "scam_signal"]
    label_vi: str
    value: float | int | str | None = None
    unit: str | None = None
    tx_ids: list[str] = Field(default_factory=list)
    detail: dict[str, Any] = Field(default_factory=dict)


# ---------- ML (section 3.3) ----------
class FeatureValue(Model):
    name: str
    label_vi: str
    value: float
    unit: str | None = None
    controllable: bool = False
    tx_ids: list[str] = Field(default_factory=list)
    evidence_id: str


class Factor(Model):
    feature: str
    label_vi: str
    direction: Literal["+", "-"]
    impact: float
    sentence_vi: str
    evidence_id: str


class CreditResult(Model):
    tier: Tier
    pd: float = Field(ge=0, le=1)
    scorecard_points: int
    model_version: str
    factors: list[Factor] = Field(default_factory=list)


class Reason(Model):
    text_vi: str
    evidence_id: str | None = None


class Decision(Model):
    status: Literal["approve", "counter_offer", "save_first"]
    tier: Tier
    max_limit: Money
    allowed_tenors: list[int] = Field(default_factory=list)
    min_down_payment: Money = 0
    reasons: list[Reason] = Field(default_factory=list)


class WhatIfChange(Model):
    feature: str
    label_vi: str
    from_value: float
    to_value: float
    action_vi: str


class WhatIfPath(Model):
    changes: list[WhatIfChange]
    weeks_needed: int
    resulting_tier: Tier
    resulting_pd: float = Field(ge=0, le=1)


# ---------- Plan calculator (section 3.4) ----------
class CashflowMonth(Model):
    month: str  # "2026-12"
    income_min: Money
    essentials_avg: Money
    payment: Money
    leftover: Money


class PlanOption(Model):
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


class PlanRequest(Model):
    amount: Money = Field(gt=0)
    item: CleanNote = Field(max_length=80)


class PlanResponse(Model):
    decision: Decision
    options: list[PlanOption]
    # The option code recommends (same rule as the chat); None when no option fits.
    recommended_option_id: str | None = None


class PurchasePlanStep(Model):
    text_vi: str
    text_en: str
    when: Day
    evidence_ids: list[str] = Field(default_factory=list)


class PurchaseAlternative(Model):
    """An alternative option, shown behind the "See other options" button."""

    # Points to the PlanOption with the same option_id in the response's `alternatives`
    option_id: str
    title_vi: str
    title_en: str
    description_vi: str
    description_en: str
    affordable: bool


class PurchasePlan(Model):
    """Code-computed purchase plan: one conclusion, dated steps, and alternatives.

    Web only displays this and never calculates numbers itself (chia_viec_02_12.md section 3, K1).
    """

    option_id: str  # chosen option, matches recommendation.option_id
    summary_vi: str
    summary_en: str
    steps: list[PurchasePlanStep]
    alternatives: list[PurchaseAlternative]
    evidence_ids: list[str] = Field(default_factory=list)


# ---------- Session, wallet (section 3.6, flows.md section 11) ----------
class SessionCreate(Model):
    persona_id: str = Field(min_length=1, max_length=40)


class SessionResponse(Model):
    token: str
    expires_at: datetime
    persona: Persona


class OkResponse(Model):
    ok: bool = True


class Piggybank(Model):
    piggy_id: str
    goal_name: str
    goal_amount: Money
    saved_amount: Money


class UpcomingBill(Model):
    bill_id: str
    biller: str
    category: str
    amount: Money
    due_date: date


class SafeToSpend(Model):
    """How much is left to spend per day: (balance - upcoming bills) / days."""

    per_day: Money
    days: int
    until: date
    balance: Money
    bills_total: Money


class WalletResponse(Model):
    balance: Money
    piggybanks: list[Piggybank] = Field(default_factory=list)
    upcoming_bills: list[UpcomingBill] = Field(default_factory=list)
    safe_to_spend: SafeToSpend | None = None
    simulated: bool = True  # simulated data, not real money


class TransactionPage(Model):
    items: list[Transaction]
    next_cursor: str | None = None


# ---------- Spending insights (alune/insights) ----------
class Band(Model):
    """A forecast figure: mid is most likely, 7 in 10 chance of falling within [low, high]."""

    low: Money
    mid: Money
    high: Money


class MonthForecast(Model):
    month: str  # "2026-11"
    as_of: Day  # computed through the end of this day
    days_passed: int
    days_in_month: int
    spent_so_far: Money
    bills_left: Money  # remaining bills due this month, added at exact amount
    end_of_month: Band | None  # None when fewer than 4 weeks of history
    usual_month: Money | None  # median total spend of prior full months
    # Which model computed the rest of the month:
    # "stats/1", "lgbm/<version>", "stats/1 (thay lgbm: ...)"
    model: str = "stats/1"
    explain_vi: str
    method_vi: str


class CategorySpend(Model):
    category: str
    label_vi: str
    spent: Money  # this month, through as_of
    usual_by_now: Money | None  # prior months, through the same day of month (median)
    share: float  # share of this month's total spend, 0..1


class DailyPoint(Model):
    """Cumulative spend through the end of `day`. actual up to as_of, band from as_of onward."""

    day: int
    actual: Money | None = None
    band: Band | None = None
    usual: Money | None = None


class Anomaly(Model):
    anomaly_id: str
    kind: Literal["transaction", "category_month"]
    category: str
    label_vi: str
    amount: Money
    usual: Money  # typical single amount (tx) or typical level by this day (category_month)
    ratio: float  # amount / usual
    day: Day
    tx_ids: list[str] = Field(default_factory=list)
    explain_vi: str


class InsightsResponse(Model):
    forecast: MonthForecast
    by_category: list[CategorySpend]
    daily: list[DailyPoint]
    anomalies: list[Anomaly]
    advice_vi: list[str]
    simulated: bool = True


class SpendForecastResponse(Model):
    """Spend over the next N days (ex-bills): 7 in 10 chance of falling within [low, high]."""

    horizon: int
    low: Money
    median: Money
    high: Money
    model: str  # "stats/1", "lgbm/20261202", or "stats/1 (thay lgbm: ...)"
    fallback_from: str | None = None
    explain_vi: str


class ForecastCard(Model):
    """Forecast model card: training data, metrics, and limitations."""

    active_impl: str
    artifact_ok: bool
    version: str | None = None
    trained_on_vi: str
    target_vi: str
    features: list[str]
    horizons: list[int]
    metrics: dict[str, dict[str, dict[str, float]]]  # "h30" -> method -> metric
    limits_vi: list[str]


class InstalmentOdds(Model):
    """Advice, not a hard gate: chance of having enough money each month for one installment."""

    amount: Money
    months: int
    instalment: Money
    monthly_income: Money | None  # median income of prior months
    bills_next_30d: Money
    spend: Band | None  # spending over the next 30 days (excluding bills)
    probability: float | None = Field(default=None, ge=0, le=1)
    suggested_months: int | None = None  # fewest months where likelihood is at least 8 in 10
    model: str | None = None
    explain_vi: str


# ---------- Income & expense records (alune/records.py) ----------
RecordKind = Literal["expense", "income"]
RecordCategory = Literal[
    "income_parttime", "income_family", "p2p_in", "food", "shopping", "transport",
    "entertainment", "bill_utility", "bill_phone", "tuition", "p2p_out", "other",
]  # fmt: skip


class TransactionUpdate(Model):
    kind: RecordKind
    amount: int = Field(ge=1_000, le=1_000_000_000)
    category: RecordCategory
    counterparty: CleanText = Field(min_length=1, max_length=80, pattern=r"\S")
    note: CleanNote | None = Field(default=None, max_length=200)


class TransactionCreate(TransactionUpdate):
    # "cash": record only; "wallet": debit/credit the simulated wallet balance
    source: Literal["cash", "wallet"] = "cash"
    date: Day | None = None  # omitted = now
    bill_id: str | None = Field(default=None, max_length=80)


class EvidenceDetail(Evidence):
    transactions: list[Transaction] = Field(default_factory=list)


class CreditResponse(CreditResult):
    what_if_next: list[WhatIfPath] = Field(default_factory=list)


# ---------- Money actions, levels A-D (decisions_2811.md 2.2, flows.md section 9) ----------
ActionType = Literal["transfer", "installment", "piggy_deposit", "piggy_withdraw", "piggy_create"]
ActionLevel = Literal["A", "B", "C", "D"]
ActionStatus = Literal["pending", "done", "cancelled", "expired", "blocked", "undone"]


class ActionRequest(Model):
    type: ActionType
    amount: Money = Field(gt=0)
    recipient_account: CleanNote | None = Field(default=None, max_length=32)
    recipient_name: CleanNote | None = Field(default=None, max_length=80)
    note: CleanNote | None = Field(default=None, max_length=500)
    piggy_id: str | None = Field(default=None, max_length=80)
    # installment: option returned by /plan or /chat
    option_id: str | None = Field(default=None, max_length=80)
    # installment: item name; piggy_create: goal name (amount is the target amount)
    item: CleanNote | None = Field(default=None, max_length=80)


class ActionBatchRequest(Model):
    """Multiple transfers in one utterance: one action per recipient, evaluated separately."""

    transfers: list[ActionRequest] = Field(min_length=2, max_length=5)


class PendingAction(Model):
    action_id: str
    type: ActionType
    amount: Money
    recipient: str | None = None
    level: ActionLevel
    expires_at: datetime
    reasons_vi: list[str] = Field(default_factory=list)
    status: ActionStatus = "pending"
    requires_reason: bool = False  # level C: must provide a reason for the transfer
    confirm_after: datetime | None = None  # level C: can only confirm after countdown ends
    confirm_code: str | None = None  # level C: simulated confirmation code the user must re-enter
    undo_until: datetime | None = None  # level A: Undo remains available until this time
    requires_pin: bool = False  # levels B, C: confirmation must include the session demo PIN
    params: dict[str, Any] = Field(default_factory=dict)  # tenor, piggy_id, option_id...


class ActionConfirm(Model):
    reason_vi: CleanNote | None = Field(default=None, max_length=300)
    confirm_code: str | None = Field(default=None, max_length=12)
    pin: str | None = Field(default=None, max_length=6)  # demo PIN, levels B and C


class PinStatus(Model):
    pin_set: bool
    # Too many failed attempts: confirmation locked until this time
    locked_until: datetime | None = None
    attempts_left: int


class PinSet(Model):
    pin: str = Field(max_length=6)
    current_pin: str | None = Field(default=None, max_length=6)  # required when changing PIN


class ActionResult(Model):
    action: PendingAction
    message_vi: str
    transaction: Transaction | None = None


# ---------- Chat (section 3.7) ----------
class ChatRequest(Model):
    conversation_id: str | None = Field(default=None, max_length=40)
    message: CleanText = Field(min_length=1, max_length=2000)
    language: Literal["vi", "en"] = "vi"  # response language


class AnswerBlock(Model):
    text: str
    evidence_ids: list[str] = Field(default_factory=list)


class Recommendation(Model):
    type: Literal["installment", "pay_now", "snpl", "wait", "block_transfer", "info"]
    title_vi: str
    option_id: str | None = None


class Card(Model):
    type: Literal["credit_readiness", "plan_compare", "scam_alert", "tx_list", "what_if"]
    data: dict[str, Any] = Field(default_factory=dict)


ChatExit = Literal["answered", "revised", "partial", "clarify", "template", "handoff"]


class ChatStep(Model):
    """A single graph step, for the "How Alune works" panel (decisions_2811.md 2.2)."""

    name: str
    status: str
    start_ms: int
    end_ms: int


class ChatMeta(Model):
    claims_total: int = 0
    claims_grounded: int = 0
    # json_schema_extra: a field serializer would otherwise drop the default from the API
    # contract (web/lib/openapi.json)
    regenerated: bool = Field(default=False, json_schema_extra={"default": False})
    fallback: bool = False
    tools_called: list[str] = Field(default_factory=list)
    latency_ms: int = Field(default=0, json_schema_extra={"default": 0})
    exit: ChatExit = "answered"  # exit path on the fallback ladder (decisions_2811.md 2.1)
    revisions: int = 0  # number of times the composer had to revise (max 2)
    steps: list[ChatStep] = Field(default_factory=list)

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


class ChatResponse(Model):
    conversation_id: str
    answer_blocks: list[AnswerBlock]
    recommendation: Recommendation | None = None
    alternatives: list[PlanOption] = Field(default_factory=list)
    # Plan for shopping questions; None when there is no item to calculate
    plan: PurchasePlan | None = None
    cards: list[Card] = Field(default_factory=list)
    evidence: dict[str, Evidence] = Field(default_factory=dict)
    meta: ChatMeta = Field(default_factory=ChatMeta)
    # Action proposed by the assistant; only executed when the user confirms via /api/actions
    pending_action: PendingAction | None = None


# ---------- Scam Guard (section 3.8) ----------
ScamType = Literal[
    "advance_fee_loan",
    "job_scam",
    "fake_shop",
    "impersonation_authority",
    "phishing_link",
    "other",
    "none",
]


class CreditReadinessResponse(Model):
    """The shape the web app (web/lib/api.ts) reads; same data as /credit plus evidence."""

    user_id: str
    credit: CreditResult
    what_if: list[WhatIfPath] = Field(default_factory=list)
    evidence: dict[str, Evidence] = Field(default_factory=dict)


# ---- Receipt scanning (alune/receipts.py) ----


class ReceiptScanRequest(Model):
    """A photo of a receipt or a banking screenshot, as base64 (a data URL is accepted)."""

    image_base64: str = Field(min_length=20, max_length=8_000_000)
    mime_type: str = Field(default="image/jpeg", max_length=64)
    filename: str | None = Field(default=None, max_length=200)


class ReceiptScanResponse(Model):
    """A draft the user checks before saving. `demo_ocr` is no longer produced (kept so old
    clients still parse); an unreadable image is a 422 `receipt_unreadable` instead."""

    kind: Literal["expense", "income"] = "expense"
    amount: int = 0
    counterparty: str
    category: str = "other"
    note: str = ""
    items: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.85, ge=0, le=1)
    source: Literal["gemini_vision", "demo_ocr"] = "demo_ocr"


class ScamCheckRequest(Model):
    text: CleanNote | None = Field(default=None, max_length=5000)
    recipient_account: CleanNote | None = Field(default=None, max_length=32)
    recipient_name: CleanNote | None = Field(default=None, max_length=80)
    amount: Money | None = None


class ScamSignal(Model):
    source: Literal["rule", "llm"]
    code: str
    quote: str  # must be a verbatim substring of the input
    reason_vi: str


class SafeAlternative(Model):
    type: Literal["open_plan", "call_hotline", "ask_family"]
    title_vi: str


class ScamResult(Model):
    check_id: str
    risk: Literal["low", "medium", "high"]
    score: float = Field(ge=0, le=1)
    scam_type: ScamType
    signals: list[ScamSignal] = Field(default_factory=list)
    advice_vi: str
    safe_alternatives: list[SafeAlternative] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)


class TransferRequest(Model):
    recipient_account: str
    recipient_name: str
    amount: Money = Field(gt=0)
    note: str | None = None
    scam_check_id: str | None = None
    confirmed_after_warning: bool = False


# ---------- Voice transfer (alune/voice.py) ----------
class VoiceParseRequest(Model):
    # Transcript heard by the browser (Web Speech API), not an audio file
    text: CleanText = Field(min_length=1, max_length=300)


class VoiceSpeakRequest(Model):
    # Read-back sentence (spoken_vi), kept short so one synthesis does not hold the CPU too long
    text: CleanText = Field(min_length=1, max_length=300)


class VoiceEngine(Model):
    # "vieneu": server speaks with VieNeu-TTS; "browser": browser speaks natively
    engine: Literal["vieneu", "browser"]


class VoiceShare(Model):
    name: str
    amount: Money


class VoiceRecordDraft(Model):
    """A spoken note about money, to confirm before it is saved (alune/voice_records.py)."""

    transcript: str
    kind: Literal["expense", "income", "split", "transfer", "unknown"]
    amount: Money | None = None  # amount to record; for bill split: the user's share
    category: str | None = None
    counterparty: str | None = None
    source: Literal["cash", "wallet"] = "cash"
    date: Day | None = None
    total: Money | None = None  # for bill split: the full bill
    shares: list[VoiceShare] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    readback_vi: str
    spoken_vi: str


class VoiceContact(Model):
    name: str
    account: str


class VoiceDraft(Model):
    """Draft to pre-fill the transfer form. Never transfers automatically."""

    transcript: str
    amount: Money | None = None
    recipient_name: str | None = None
    recipient_account: str | None = None
    note: str | None = None
    known_contact: bool = False  # matched exactly one person in the demo contacts
    # Multiple contacts with the same name
    candidates: list[VoiceContact] = Field(default_factory=list)
    missing: list[Literal["amount", "recipient", "account"]] = Field(default_factory=list)
    readback_vi: str  # displayed on the card
    spoken_vi: str  # for the browser to read aloud


class VoiceBatchDraft(Model):
    """One utterance for 1+ recipients: one draft per person. Never transfers automatically."""

    transcript: str
    transfers: list[VoiceDraft] = Field(default_factory=list)  # empty when not understood
    total: Money | None = None  # sum of amounts; None when any transfer is missing an amount
    issue_vi: str | None = None  # why nothing was filled
    readback_vi: str
    spoken_vi: str


# ---------- Transfer from image or message (K2, alune/transfer_scan.py) ----------
TransferField = Literal["bank", "recipient_account", "recipient_name", "amount", "note"]


class TransferScanRequest(Model):
    """Photo, pasted message, or decoded VietQR string: exactly one of the three."""

    image_base64: str | None = Field(default=None, min_length=20, max_length=8_000_000)
    mime_type: str = Field(default="image/jpeg", max_length=64)
    text: CleanNote | None = Field(default=None, max_length=2000)
    qr_text: str | None = Field(default=None, min_length=1, max_length=1000)  # decoded VietQR

    @model_validator(mode="after")
    def _one_source(self) -> "TransferScanRequest":
        given = [
            bool(self.text and self.text.strip()),
            self.image_base64 is not None,
            bool(self.qr_text and self.qr_text.strip()),
        ]
        if sum(given) != 1:
            raise ValueError("gửi đúng một trong ảnh, văn bản hoặc chuỗi QR")
        return self


class TransferConfidence(Model):
    """Confidence 0-1 per field; 0 when that field could not be read."""

    bank: float = Field(default=0, ge=0, le=1)
    recipient_account: float = Field(default=0, ge=0, le=1)
    recipient_name: float = Field(default=0, ge=0, le=1)
    amount: float = Field(default=0, ge=0, le=1)
    note: float = Field(default=0, ge=0, le=1)


class TransferScanResponse(Model):
    """Fields read by AI for the user to review and edit. Never transfers automatically.

    `action` is a transfer waiting for confirmation (levels B, C) or blocked (D), evaluated
    just like a user-created transfer. If the user edits a field, the web cancels this action
    and calls POST /api/actions with the edited fields.
    """

    source: Literal["image", "text", "qr"]
    # model: AI reading; rules: code rules; qr: VietQR decoding without calling AI
    reader: Literal["model", "rules", "qr"]
    bank: str | None = None
    recipient_account: str | None = None
    recipient_name: str | None = None
    amount: Money | None = None
    note: str | None = None
    confidence: TransferConfidence
    missing: list[Literal["amount", "recipient"]] = Field(default_factory=list)
    unsure: list[TransferField] = Field(default_factory=list)  # confidence below threshold
    scam: ScamResult
    action: PendingAction | None = None
    # Why no transfer action was created; for QR: reminder to check the name
    issue_vi: str | None = None
