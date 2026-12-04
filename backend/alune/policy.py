"""
Which level an action with money gets (decisions_2811.md 2.2, flows.md 9). Pure code over
alune/policy.yaml; the assistant only proposes, this decides.

| Level | When |
|---|---|
| A | deposit ≤ 200.000đ into one's own piggy bank: done at once, undo for 10 s |
| B | transfer ≤ 2.000.000đ to someone already paid; installment in the limit; piggy withdrawal |
| C | first-time recipient; amount > 3 × the usual transfer; scam risk medium |
| D | scam risk high; reported account; account quoted in a high-risk message; invalid plan |
"""

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel

from alune.domain.money import format_vnd
from alune.schemas import ActionLevel, ActionRequest, Money

POLICY_FILE = Path(__file__).resolve().parent / "policy.yaml"


class _LevelA(BaseModel):
    piggy_deposit_max: Money


class _LevelB(BaseModel):
    known_recipient_max: Money


class _LevelC(BaseModel):
    unusual_multiplier: float


class _Pin(BaseModel):
    levels: list[ActionLevel]
    max_attempts: int
    lock_s: int


class Policy(BaseModel):
    version: int
    action_ttl_s: int
    undo_window_s: int
    countdown_s: int
    level_a: _LevelA
    level_b: _LevelB
    level_c: _LevelC
    pin: _Pin
    reported_accounts: list[str]
    hotline_vi: str


@lru_cache
def load_policy(path: str = str(POLICY_FILE)) -> Policy:
    return Policy.model_validate(yaml.safe_load(Path(path).read_text(encoding="utf-8")))


@dataclass(frozen=True)
class PolicyContext:
    balance: Money
    own_piggy_id: str
    known_recipients: frozenset[str] = frozenset()
    usual_transfer: Money = 200_000
    flagged_accounts: frozenset[str] = frozenset()
    scam_risk: str | None = None  # Scam Guard on the note and the recipient's name
    installment_valid: bool = False
    installment_problem: str | None = None


@dataclass(frozen=True)
class Classification:
    level: ActionLevel
    reasons_vi: list[str] = field(default_factory=list)


def _key(value: str | None) -> str:
    return " ".join((value or "").lower().split())


def classify(request: ActionRequest, ctx: PolicyContext, policy: Policy) -> Classification:
    if request.type == "piggy_create":
        # An empty piggy bank of one's own: no money moves, so it runs at once and can be undone
        return Classification("A", ["Tạo heo đất mới của chính bạn, chưa có tiền nào di chuyển."])

    if request.type == "piggy_deposit":
        if request.amount <= policy.level_a.piggy_deposit_max:
            return Classification("A", ["Nạp vào heo đất của chính bạn, hoàn tác được."])
        return Classification(
            "B", [f"Số tiền trên {format_vnd(policy.level_a.piggy_deposit_max)}."]
        )

    if request.type == "piggy_withdraw":
        return Classification("B", ["Rút tiền tiết kiệm từ heo đất về ví cần xác nhận bằng PIN."])

    if request.type == "installment":
        if not ctx.installment_valid:
            return Classification(
                "D", [ctx.installment_problem or "Phương án trả góp không hợp lệ."]
            )
        return Classification("B", ["Trả góp trong hạn mức code đã tính cho bạn."])

    return _classify_transfer(request, ctx, policy)


def _classify_transfer(
    request: ActionRequest, ctx: PolicyContext, policy: Policy
) -> Classification:
    """D when any sign of a scam, C when anything is unusual, B otherwise."""
    account = (request.recipient_account or "").strip()
    reasons_d: list[str] = []
    if account and account in policy.reported_accounts:
        reasons_d.append("Tài khoản nhận nằm trong danh sách bị báo cáo lừa đảo.")
    if account and account in ctx.flagged_accounts:
        reasons_d.append("Số tài khoản này xuất hiện trong tin nhắn lừa đảo bạn vừa kiểm tra.")
    if ctx.scam_risk == "high":
        reasons_d.append("Nội dung chuyển tiền có dấu hiệu lừa đảo rõ ràng.")
    if reasons_d:
        return Classification("D", reasons_d)

    reasons_c: list[str] = []
    known = (
        _key(request.recipient_name) in ctx.known_recipients
        or _key(account) in ctx.known_recipients
    )
    if not known:
        reasons_c.append("Lần đầu bạn chuyển cho người này.")
    if request.amount > policy.level_c.unusual_multiplier * ctx.usual_transfer:
        reasons_c.append(
            f"Số tiền lớn hơn {policy.level_c.unusual_multiplier:g} lần mức bạn thường chuyển "
            f"({format_vnd(ctx.usual_transfer)})."
        )
    if ctx.scam_risk == "medium":
        reasons_c.append("Nội dung chuyển tiền có vài dấu hiệu cần kiểm tra lại.")
    if known and request.amount > policy.level_b.known_recipient_max:
        reasons_c.append(f"Số tiền trên {format_vnd(policy.level_b.known_recipient_max)}.")
    if reasons_c:
        return Classification("C", reasons_c)
    return Classification("B", ["Người nhận quen, số tiền trong mức bình thường."])
