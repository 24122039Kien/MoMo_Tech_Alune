"""HỢP ĐỒNG CHUNG giữa ML, Backend và Frontend (implementation_plan.md mục 3).

Quy tắc:
- Tiền luôn là số nguyên VND (`Money`). Không dùng float cho tiền.
- Thời gian là ISO 8601, múi giờ Asia/Ho_Chi_Minh.
- Sửa file này = sửa hợp đồng: báo cả nhóm, sinh lại web/lib/openapi.json trong cùng PR.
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
    # "Hôm nay" của ví demo (DEMO_TODAY): web so với NEXT_PUBLIC_DEMO_TODAY của nó
    demo_today: Day


# ---------- Persona, ví, giao dịch ----------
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
    amount: Money  # dương = tiền vào, âm = tiền ra
    category: str
    counterparty: str
    counterparty_type: Literal["employer", "family", "merchant", "biller", "p2p", "piggy"]
    note: str | None = None
    cash: bool = False  # khoản ghi tay trả bằng tiền mặt: không trừ số dư ví


# ---------- Evidence: đơn vị của "proof" ----------
class Evidence(Model):
    evidence_id: str  # ổn định, không sinh ngẫu nhiên
    kind: Literal["feature", "transactions", "calculation", "model_factor", "scam_signal"]
    label_vi: str
    value: float | int | str | None = None
    unit: str | None = None
    tx_ids: list[str] = Field(default_factory=list)
    detail: dict[str, Any] = Field(default_factory=dict)


# ---------- ML (mục 3.3) ----------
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


# ---------- Plan calculator (mục 3.4) ----------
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
    """Một phương án khác, hiện sau nút "Xem phương án khác"."""

    option_id: str  # trỏ tới PlanOption cùng option_id trong `alternatives` của câu trả lời
    title_vi: str
    title_en: str
    description_vi: str
    description_en: str
    affordable: bool


class PurchasePlan(Model):
    """Kế hoạch mua do code tính: một kết luận, các bước có mốc ngày, các phương án khác.

    Web chỉ hiển thị, không tự tính số (chia_viec_02_12.md mục 3, K1).
    """

    option_id: str  # phương án được chọn, trùng recommendation.option_id
    summary_vi: str
    summary_en: str
    steps: list[PurchasePlanStep]
    alternatives: list[PurchaseAlternative]
    evidence_ids: list[str] = Field(default_factory=list)


# ---------- Session, ví (mục 3.6, flows.md mục 11) ----------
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
    """Còn được tiêu bao nhiêu mỗi ngày: (số dư - hóa đơn đến hạn) / số ngày."""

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
    simulated: bool = True  # dữ liệu mô phỏng, không phải tiền thật


class TransactionPage(Model):
    items: list[Transaction]
    next_cursor: str | None = None


# ---------- Phân tích chi tiêu (alune/insights) ----------
class Band(Model):
    """Một con số dự báo: giữa là khả năng nhất, 7 trên 10 khả năng nằm trong [low, high]."""

    low: Money
    mid: Money
    high: Money


class MonthForecast(Model):
    month: str  # "2026-11"
    as_of: Day  # tính tới hết ngày này
    days_passed: int
    days_in_month: int
    spent_so_far: Money
    bills_left: Money  # hóa đơn còn đến hạn trong tháng, cộng đúng số tiền
    end_of_month: Band | None  # None khi chưa đủ 4 tuần lịch sử
    usual_month: Money | None  # trung vị tổng chi các tháng trọn trước đó
    # Ai tính phần còn lại của tháng: "stats/1", "lgbm/<version>", "stats/1 (thay lgbm: ...)"
    model: str = "stats/1"
    explain_vi: str
    method_vi: str


class CategorySpend(Model):
    category: str
    label_vi: str
    spent: Money  # tháng này, tới as_of
    usual_by_now: Money | None  # các tháng trước, tới cùng ngày (trung vị)
    share: float  # phần của tổng chi tháng này, 0..1


class DailyPoint(Model):
    """Chi lũy kế tới hết ngày `day` của tháng. actual có tới as_of, band có từ as_of."""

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
    usual: Money  # một khoản thường (transaction) hoặc mức thường tới cùng ngày (category_month)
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
    """Chi tiêu N ngày tới (không gồm hóa đơn): 7 trên 10 khả năng nằm trong [low, high]."""

    horizon: int
    low: Money
    median: Money
    high: Money
    model: str  # "stats/1", "lgbm/20261202", hoặc "stats/1 (thay lgbm: ...)"
    fallback_from: str | None = None
    explain_vi: str


class ForecastCard(Model):
    """Thẻ model dự báo: dữ liệu huấn luyện, số đo, giới hạn."""

    active_impl: str
    artifact_ok: bool
    version: str | None = None
    trained_on_vi: str
    target_vi: str
    features: list[str]
    horizons: list[int]
    metrics: dict[str, dict[str, dict[str, float]]]  # "h30" -> phương pháp -> chỉ số
    limits_vi: list[str]


class InstalmentOdds(Model):
    """Lời khuyên, không phải cổng chặn: khả năng tháng nào cũng còn đủ tiền trả một kỳ."""

    amount: Money
    months: int
    instalment: Money
    monthly_income: Money | None  # trung vị thu nhập các tháng trước
    bills_next_30d: Money
    spend: Band | None  # chi tiêu 30 ngày tới (không gồm hóa đơn)
    probability: float | None = Field(default=None, ge=0, le=1)
    suggested_months: int | None = None  # số kỳ ít nhất mà khả năng từ 8 trên 10
    model: str | None = None
    explain_vi: str


# ---------- Ghi chép thu chi (alune/records.py) ----------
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
    # "cash": chỉ ghi chép; "wallet": trừ/cộng số dư ví mô phỏng
    source: Literal["cash", "wallet"] = "cash"
    date: Day | None = None  # trống = bây giờ
    bill_id: str | None = Field(default=None, max_length=80)


class EvidenceDetail(Evidence):
    transactions: list[Transaction] = Field(default_factory=list)


class CreditResponse(CreditResult):
    what_if_next: list[WhatIfPath] = Field(default_factory=list)


# ---------- Hành động có tiền, mức A–D (decisions_2811.md 2.2, flows.md mục 9) ----------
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
    # trả góp: phương án do /plan hoặc /chat đưa ra
    option_id: str | None = Field(default=None, max_length=80)
    # trả góp: tên món hàng; piggy_create: tên quỹ (amount là số tiền mục tiêu)
    item: CleanNote | None = Field(default=None, max_length=80)


class ActionBatchRequest(Model):
    """Vài khoản chuyển trong một câu nói: mỗi người một hành động, xét như chuyển riêng."""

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
    requires_reason: bool = False  # mức C: phải trả lời lý do chuyển tiền
    confirm_after: datetime | None = None  # mức C: hết đếm ngược mới được xác nhận
    confirm_code: str | None = None  # mức C: mã xác nhận giả lập người dùng phải nhập lại
    undo_until: datetime | None = None  # mức A: còn Hoàn tác được tới lúc này
    requires_pin: bool = False  # mức B, C: xác nhận phải kèm PIN demo của phiên
    params: dict[str, Any] = Field(default_factory=dict)  # kỳ hạn, piggy_id, option_id...


class ActionConfirm(Model):
    reason_vi: CleanNote | None = Field(default=None, max_length=300)
    confirm_code: str | None = Field(default=None, max_length=12)
    pin: str | None = Field(default=None, max_length=6)  # PIN demo, mức B và C


class PinStatus(Model):
    pin_set: bool
    locked_until: datetime | None = None  # sai quá số lần: khóa xác nhận tới lúc này
    attempts_left: int


class PinSet(Model):
    pin: str = Field(max_length=6)
    current_pin: str | None = Field(default=None, max_length=6)  # bắt buộc khi đổi PIN


class ActionResult(Model):
    action: PendingAction
    message_vi: str
    transaction: Transaction | None = None


# ---------- Chat (mục 3.7) ----------
class ChatRequest(Model):
    conversation_id: str | None = Field(default=None, max_length=40)
    message: CleanText = Field(min_length=1, max_length=2000)
    language: Literal["vi", "en"] = "vi"  # ngôn ngữ của câu trả lời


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
    """Một bước của graph, cho bảng "Cách Alune hoạt động" (decisions_2811.md 2.2)."""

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
    exit: ChatExit = "answered"  # lối ra của thang thoát (decisions_2811.md 2.1)
    revisions: int = 0  # số lần composer phải sửa (tối đa 2)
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
    # Kế hoạch cho câu hỏi mua sắm; None khi không có món nào để tính
    plan: PurchasePlan | None = None
    cards: list[Card] = Field(default_factory=list)
    evidence: dict[str, Evidence] = Field(default_factory=dict)
    meta: ChatMeta = Field(default_factory=ChatMeta)
    # Hành động trợ lý đề xuất; chỉ thực hiện khi người dùng xác nhận qua /api/actions
    pending_action: PendingAction | None = None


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


class CreditReadinessResponse(Model):
    """The shape the web app (web/lib/api.ts) reads; same data as /credit plus evidence."""

    user_id: str
    credit: CreditResult
    what_if: list[WhatIfPath] = Field(default_factory=list)
    evidence: dict[str, Evidence] = Field(default_factory=dict)


# ---- Quét hóa đơn (alune/receipts.py) ----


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
    quote: str  # phải là chuỗi con nguyên văn của input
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


# ---------- Chuyển tiền bằng giọng nói (alune/voice.py) ----------
class VoiceParseRequest(Model):
    # Câu trình duyệt nghe được (Web Speech API), không phải file âm thanh
    text: CleanText = Field(min_length=1, max_length=300)


class VoiceSpeakRequest(Model):
    # Câu đọc lại (spoken_vi), không quá dài để một lần đọc không giữ CPU quá lâu
    text: CleanText = Field(min_length=1, max_length=300)


class VoiceEngine(Model):
    # "vieneu": server đọc bằng VieNeu-TTS; "browser": trình duyệt tự đọc
    engine: Literal["vieneu", "browser"]


class VoiceShare(Model):
    name: str
    amount: Money


class VoiceRecordDraft(Model):
    """A spoken note about money, to confirm before it is saved (alune/voice_records.py)."""

    transcript: str
    kind: Literal["expense", "income", "split", "transfer", "unknown"]
    amount: Money | None = None  # khoản sẽ ghi; chia tiền: phần của người dùng
    category: str | None = None
    counterparty: str | None = None
    source: Literal["cash", "wallet"] = "cash"
    date: Day | None = None
    total: Money | None = None  # chia tiền: cả hóa đơn
    shares: list[VoiceShare] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    readback_vi: str
    spoken_vi: str


class VoiceContact(Model):
    name: str
    account: str


class VoiceDraft(Model):
    """Bản nháp điền vào form chuyển tiền. Không bao giờ tự chuyển."""

    transcript: str
    amount: Money | None = None
    recipient_name: str | None = None
    recipient_account: str | None = None
    note: str | None = None
    known_contact: bool = False  # khớp đúng một người trong danh bạ demo
    candidates: list[VoiceContact] = Field(default_factory=list)  # nhiều người trùng tên
    missing: list[Literal["amount", "recipient", "account"]] = Field(default_factory=list)
    readback_vi: str  # hiển thị trên thẻ
    spoken_vi: str  # để trình duyệt đọc lại


class VoiceBatchDraft(Model):
    """Một câu nói cho một hay nhiều người: mỗi người một bản nháp. Không bao giờ tự chuyển."""

    transcript: str
    transfers: list[VoiceDraft] = Field(default_factory=list)  # rỗng khi chưa hiểu
    total: Money | None = None  # tổng các khoản; None khi còn khoản thiếu số tiền
    issue_vi: str | None = None  # vì sao không điền gì
    readback_vi: str
    spoken_vi: str


# ---------- Chuyển tiền từ ảnh hoặc tin nhắn (K2, alune/transfer_scan.py) ----------
TransferField = Literal["bank", "recipient_account", "recipient_name", "amount", "note"]


class TransferScanRequest(Model):
    """Ảnh chụp, tin nhắn dán vào, hoặc chuỗi đã giải mã từ mã VietQR: đúng một trong ba."""

    image_base64: str | None = Field(default=None, min_length=20, max_length=8_000_000)
    mime_type: str = Field(default="image/jpeg", max_length=64)
    text: CleanNote | None = Field(default=None, max_length=2000)
    qr_text: str | None = Field(default=None, min_length=1, max_length=1000)  # VietQR đã giải mã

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
    """Độ tin cậy 0–1 của từng trường; 0 khi không đọc được trường đó."""

    bank: float = Field(default=0, ge=0, le=1)
    recipient_account: float = Field(default=0, ge=0, le=1)
    recipient_name: float = Field(default=0, ge=0, le=1)
    amount: float = Field(default=0, ge=0, le=1)
    note: float = Field(default=0, ge=0, le=1)


class TransferScanResponse(Model):
    """Các trường AI đọc được để người dùng kiểm tra và sửa. Không bao giờ tự chuyển.

    `action` là lệnh chuyển đang chờ xác nhận (mức B, C) hoặc bị chặn (D), xét y như lệnh
    chuyển người dùng tự tạo. Người dùng sửa một trường thì web hủy lệnh này và gọi
    POST /api/actions với các trường đã sửa.
    """

    source: Literal["image", "text", "qr"]
    # model: AI đọc; rules: luật bằng code; qr: giải mã mã VietQR, không gọi AI
    reader: Literal["model", "rules", "qr"]
    bank: str | None = None
    recipient_account: str | None = None
    recipient_name: str | None = None
    amount: Money | None = None
    note: str | None = None
    confidence: TransferConfidence
    missing: list[Literal["amount", "recipient"]] = Field(default_factory=list)
    unsure: list[TransferField] = Field(default_factory=list)  # độ tin cậy dưới ngưỡng
    scam: ScamResult
    action: PendingAction | None = None
    issue_vi: str | None = None  # vì sao chưa tạo lệnh chuyển; với QR: lời nhắc kiểm tra tên
