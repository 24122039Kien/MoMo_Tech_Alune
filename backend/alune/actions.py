"""
Actions with money (decisions_2811.md 2.2, flows.md 9): propose, confirm, cancel, undo.

- The assistant only proposes (origin "assistant"): nothing runs until the user confirms.
- An action the user starts at level A runs at once and can be undone for 10 seconds.
- Confirming classifies the action AGAIN from the stored request and the current state;
  the level the client shows or sends is never trusted.
- An action id works once: the switch to "done" is a conditional UPDATE on the status.
- Requests of one session that touch money run one at a time (sessions.lock_session),
  so nothing commits between checking the balance and spending it.
- Every effect is a session event (the session's overlay); demo data is never written.
"""

import hmac
import secrets
from datetime import timedelta

from sqlalchemy import update
from sqlalchemy.orm import Session

from alune import clock, pin
from alune.domain.money import format_vnd
from alune.errors import AluneError
from alune.llm.tools import Toolbox
from alune.models import ActionRow, SessionEvent
from alune.policy import Classification, PolicyContext, classify, load_policy
from alune.scam import guard
from alune.schemas import (
    ActionConfirm,
    ActionRequest,
    ActionResult,
    PendingAction,
    PlanOption,
    Transaction,
)
from alune.sessions import SessionContext, lock_session
from alune.wallet import WalletView, load_view


def to_schema(row: ActionRow) -> PendingAction:
    return PendingAction(
        action_id=row.action_id,
        type=row.type,  # type: ignore[arg-type]
        amount=row.amount,
        recipient=row.params.get("recipient"),
        level=row.level,  # type: ignore[arg-type]
        expires_at=clock.to_vn(row.expires_at),  # type: ignore[arg-type]
        reasons_vi=row.reasons,
        status=row.status,  # type: ignore[arg-type]
        requires_reason=row.level == "C" and row.status == "pending",
        confirm_after=clock.to_vn(row.confirm_after),
        confirm_code=row.confirm_code if row.status == "pending" else None,
        undo_until=clock.to_vn(row.undo_until),
        requires_pin=row.status == "pending" and row.level in load_policy().pin.levels,
        params={k: v for k, v in row.params.items() if k != "recipient"},
    )


# ----- context ----- #


def _installment_option(
    toolbox: Toolbox, ctx: SessionContext, request: ActionRequest
) -> tuple[PlanOption | None, str | None]:
    decision = toolbox.decide(ctx.user_id, request.amount).data
    if decision.status == "save_first":
        return None, "Code khuyên tích lũy trước, chưa nên trả góp khoản này."
    options = toolbox.plan_purchase(ctx.user_id, request.amount, request.item or "món hàng").data
    option = next((o for o in options if o.option_id == request.option_id), None)
    if option is None or option.type != "installment":
        return None, "Không có phương án trả góp này cho số tiền đó."
    if not option.affordable:
        return None, "Khoản trả mỗi tháng vượt ngưỡng an toàn so với thu nhập tháng thấp nhất."
    return option, None


def _context(
    view: WalletView,
    request: ActionRequest,
    toolbox: Toolbox,
    ctx: SessionContext,
    source_risk: str | None = None,
) -> tuple[PolicyContext, PlanOption | None]:
    scam_risk = None
    if request.type == "transfer":
        text = " ".join(x for x in (request.note, request.recipient_name) if x)
        if text.strip():
            scam_risk = guard.scam_check(text).data.risk
        # The message or photo the transfer was read from (alune/transfer_scan.py)
        if source_risk is not None and guard.LEVELS[source_risk] > guard.LEVELS.get(
            scam_risk or "low", 0
        ):
            scam_risk = source_risk
    option, problem = (None, None)
    if request.type == "installment":
        option, problem = _installment_option(toolbox, ctx, request)
    policy_ctx = PolicyContext(
        balance=view.balance,
        own_piggy_id=view.data.piggy["piggy_id"],
        known_recipients=frozenset(view.known_recipients()),
        usual_transfer=view.usual_transfer(),
        flagged_accounts=frozenset(view.flagged_accounts()),
        scam_risk=scam_risk,
        installment_valid=option is not None,
        installment_problem=problem,
    )
    return policy_ctx, option


MAX_PIGGIES = 8
MAX_PIGGY_GOAL = 1_000_000_000


def _check_new_piggy(request: ActionRequest, view: WalletView) -> None:
    name = " ".join((request.item or "").split())
    if len(name) < 2:
        raise AluneError("Bạn đặt tên cho heo đất nhé.", code="missing_piggy_name", status_code=422)
    if request.amount > MAX_PIGGY_GOAL:
        raise AluneError(
            f"Mục tiêu tối đa {format_vnd(MAX_PIGGY_GOAL)}.", code="goal_too_big", status_code=422
        )
    piggies = view.piggies()
    if len(piggies) >= MAX_PIGGIES:
        raise AluneError(
            f"Bạn đã có {MAX_PIGGIES} heo đất, tối đa là {MAX_PIGGIES}.",
            code="too_many_piggies",
            status_code=422,
        )
    if any(p.goal_name.casefold() == name.casefold() for p in piggies):
        raise AluneError(
            f"Bạn đã có heo đất tên “{name}” rồi.", code="duplicate_piggy", status_code=409
        )


def _check_feasible(request: ActionRequest, view: WalletView) -> None:
    if request.type == "piggy_create":
        _check_new_piggy(request, view)
        return
    if request.type in ("piggy_deposit", "piggy_withdraw") and request.piggy_id not in (
        None,
        *view.piggy_ids(),
    ):
        raise AluneError(
            "Chỉ nạp được vào heo đất của chính bạn.", code="not_own_piggy", status_code=403
        )
    if request.type in ("transfer", "piggy_deposit") and request.amount > view.balance:
        raise AluneError(
            f"Số dư khả dụng của bạn không đủ. Bạn hiện có {format_vnd(view.balance)}.",
            code="insufficient_balance",
            status_code=422,
        )
    if request.type == "piggy_withdraw" and request.amount > (
        saved := view.piggy(request.piggy_id).saved_amount
    ):
        raise AluneError(
            f"Heo đất chỉ còn {format_vnd(saved)}, không rút quá số này được.",
            code="insufficient_piggy",
            status_code=422,
        )
    if request.type == "transfer" and not (request.recipient_account or request.recipient_name):
        raise AluneError("Thiếu người nhận.", code="missing_recipient", status_code=422)


def _recipient(request: ActionRequest, view: WalletView) -> str | None:
    if request.type in ("piggy_deposit", "piggy_withdraw"):
        return f"Heo đất: {view.piggy(request.piggy_id).goal_name}"
    if request.type == "piggy_create":
        return f"Heo đất mới: {' '.join((request.item or '').split())}"
    if request.type == "installment":
        return request.item
    name = request.recipient_name or ""
    return f"{name} ({request.recipient_account})" if request.recipient_account else name


# ----- propose ----- #


def propose(
    db: Session,
    ctx: SessionContext,
    request: ActionRequest,
    toolbox: Toolbox,
    origin: str = "user",
    source_risk: str | None = None,
) -> PendingAction:
    """`source_risk`: Scam Guard's risk of the message the request was read from, if any."""
    lock_session(db, ctx)
    view = load_view(db, ctx)
    row = _propose(db, ctx, view, request, toolbox, origin, source_risk=source_risk)
    if row.level == "A" and origin == "user":
        policy = load_policy()
        now = clock.now()
        _mark_done(db, row, now, None)
        _execute(db, ctx, row, view)
        row.undo_until = now + timedelta(seconds=policy.undo_window_s)
    db.commit()
    return to_schema(row)


def propose_batch(
    db: Session,
    ctx: SessionContext,
    requests: list[ActionRequest],
    toolbox: Toolbox,
    origin: str = "user",
) -> list[PendingAction]:
    """Several transfers said in one sentence: one action each, all or none.

    Each is classified and confirmed exactly like the same transfer made alone (levels A-D,
    PIN, its own transaction); the batch only saves the user from saying and starting them one
    by one. The sum must fit the balance, so the user does not confirm the first person only to
    learn that the second cannot be paid. `batch_id` marks the actions that were made together.
    """
    lock_session(db, ctx)
    if any(r.type != "transfer" for r in requests):
        raise AluneError(
            "Chỉ chuyển tiền cho nhiều người cùng lúc được.",
            code="not_a_transfer",
            status_code=422,
        )
    view = load_view(db, ctx)
    total = sum(r.amount for r in requests)
    if total > view.balance:
        raise AluneError(
            f"Tổng {format_vnd(total)} lớn hơn số dư {format_vnd(view.balance)}.",
            code="insufficient_balance",
            status_code=422,
        )
    batch_id = f"bat_{secrets.token_urlsafe(6)}"
    rows = [_propose(db, ctx, view, r, toolbox, origin, batch_id) for r in requests]
    db.commit()
    return [to_schema(row) for row in rows]


def _propose(
    db: Session,
    ctx: SessionContext,
    view: WalletView,
    request: ActionRequest,
    toolbox: Toolbox,
    origin: str,
    batch_id: str | None = None,
    source_risk: str | None = None,
) -> ActionRow:
    """The action row for one request, added to the session but not committed."""
    _check_feasible(request, view)
    policy = load_policy()
    policy_ctx, option = _context(view, request, toolbox, ctx, source_risk)
    result: Classification = classify(request, policy_ctx, policy)
    now = clock.now()

    params: dict = {"recipient": _recipient(request, view)}
    if batch_id:
        params["batch_id"] = batch_id
    if source_risk is not None and source_risk != "low":
        params["source_risk"] = source_risk  # kept for the classification at confirm
    if request.type in ("piggy_deposit", "piggy_withdraw"):
        params["piggy_id"] = view.piggy(request.piggy_id).piggy_id
    if request.type == "piggy_create":
        params["goal_name"] = " ".join((request.item or "").split())
    if option is not None:
        params |= {
            "option_id": option.option_id,
            "months": option.months,
            "monthly_payment": option.monthly_payment,
            "item": request.item,
        }
    row = ActionRow(
        action_id=f"act_{secrets.token_urlsafe(9)}",
        token_hash=ctx.token_hash,
        type=request.type,
        amount=request.amount,
        level=result.level,
        status="blocked" if result.level == "D" else "pending",
        origin=origin,
        request=request.model_dump(mode="json"),
        reasons=result.reasons_vi + ([policy.hotline_vi] if result.level == "D" else []),
        params=params,
        created_at=now,
        expires_at=now + timedelta(seconds=policy.action_ttl_s),
    )
    if result.level == "C":
        row.confirm_after = now + timedelta(seconds=policy.countdown_s)
        row.confirm_code = f"{secrets.randbelow(10**6):06d}"
    db.add(row)
    db.flush()
    return row


# ----- confirm, cancel, undo ----- #


def _owned(db: Session, ctx: SessionContext, action_id: str) -> ActionRow:
    row = db.get(ActionRow, action_id)
    if row is None:
        raise AluneError("Không tìm thấy hành động này.", code="not_found", status_code=404)
    if row.token_hash != ctx.token_hash:
        raise AluneError(
            "Hành động này không thuộc phiên của bạn.", code="not_owner", status_code=403
        )
    return row


def _mark_done(db: Session, row: ActionRow, now, reason: str | None) -> None:  # type: ignore[no-untyped-def]
    """pending -> done exactly once, even if two confirms arrive together."""
    changed = db.execute(
        update(ActionRow)
        .where(ActionRow.action_id == row.action_id, ActionRow.status == "pending")
        .values(status="done", done_at=now, reason_given=reason)
        .execution_options(synchronize_session=False)
    ).rowcount
    if changed != 1:
        db.rollback()
        raise AluneError("Hành động này đã được xử lý rồi.", code="already_used", status_code=409)
    row.status, row.done_at, row.reason_given = "done", now, reason


def _execute(
    db: Session, ctx: SessionContext, row: ActionRow, view: WalletView
) -> Transaction | None:
    now = clock.wallet_now()  # the transaction's time on the wallet, not the action's
    request = ActionRequest.model_validate(row.request)
    transaction = None
    if request.type == "transfer":
        transaction = Transaction(
            tx_id=f"tx_sim_{row.action_id}",
            ts=now,
            amount=-row.amount,
            category="p2p_out",
            counterparty=request.recipient_name or request.recipient_account or "Người nhận",
            counterparty_type="p2p",
            note=request.note,
        )
        payload = {
            "amount": row.amount,
            "recipient_name": request.recipient_name,
            "account": request.recipient_account,
        }
    elif request.type == "piggy_deposit":
        transaction = Transaction(
            tx_id=f"tx_sim_{row.action_id}",
            ts=now,
            amount=-row.amount,
            category="piggy_in",
            counterparty=row.params["recipient"],
            counterparty_type="piggy",
            note=None,
        )
        payload = {"amount": row.amount, "piggy_id": row.params["piggy_id"]}
    elif request.type == "piggy_withdraw":
        # Money comes back from the piggy bank: it is savings moved, not income
        transaction = Transaction(
            tx_id=f"tx_sim_{row.action_id}",
            ts=now,
            amount=row.amount,
            category="piggy_out",
            counterparty=row.params["recipient"],
            counterparty_type="piggy",
            note=None,
        )
        payload = {"amount": row.amount, "piggy_id": row.params["piggy_id"]}
    elif request.type == "piggy_create":
        # No money moves: the event only adds an empty piggy bank to the session's wallet
        payload = {
            "piggy_id": f"piggy_{row.action_id}",
            "goal_name": row.params["goal_name"],
            "goal_amount": row.amount,
        }
    else:
        payload = {
            "amount": row.amount,
            **{k: row.params.get(k) for k in ("option_id", "months", "monthly_payment", "item")},
        }
    if transaction is not None:
        payload["transaction"] = transaction.model_dump(mode="json")
    event = SessionEvent(
        token_hash=ctx.token_hash,
        kind=request.type,
        payload=payload,
        created_at=clock.now(),
        undone=False,
    )
    db.add(event)
    db.flush()
    row.event_id = event.id
    return transaction


def confirm(
    db: Session, ctx: SessionContext, action_id: str, body: ActionConfirm, toolbox: Toolbox
) -> ActionResult:
    lock_session(db, ctx)
    row = _owned(db, ctx, action_id)
    now = clock.now()
    if row.status == "blocked":
        raise AluneError("Hành động này bị chặn vì rủi ro cao.", code="blocked", status_code=409)
    if row.status != "pending":
        raise AluneError("Hành động này đã được xử lý rồi.", code="already_used", status_code=409)
    if now > clock.aware(row.expires_at):
        row.status = "expired"
        db.commit()
        raise AluneError("Đề xuất đã hết hạn, bạn tạo lại nhé.", code="expired", status_code=410)

    # Classified again from the stored request and today's state, never from the client
    request = ActionRequest.model_validate(row.request)
    view = load_view(db, ctx)
    _check_feasible(request, view)
    policy = load_policy()
    policy_ctx, _ = _context(view, request, toolbox, ctx, row.params.get("source_risk"))
    result = classify(request, policy_ctx, policy)
    if result.level == "D":
        row.level, row.status = "D", "blocked"
        row.reasons = result.reasons_vi + [policy.hotline_vi]
        db.commit()
        return ActionResult(
            action=to_schema(row), message_vi="Đã chặn: rủi ro tăng khi kiểm tra lại."
        )
    if result.level == "C" and row.confirm_code is None:
        # Riskier than when it was proposed: it now needs the stronger confirmation
        row.level, row.reasons = "C", result.reasons_vi
        row.confirm_after = now + timedelta(seconds=policy.countdown_s)
        row.confirm_code = f"{secrets.randbelow(10**6):06d}"
        db.commit()
        raise AluneError(
            "Cần xác nhận tăng cường cho hành động này.",
            code="needs_strong_confirm",
            status_code=409,
        )
    if result.level == "C":
        if not (body.reason_vi and len(body.reason_vi.strip()) >= 3):
            raise AluneError(
                "Bạn cho biết lý do chuyển tiền nhé.", code="reason_required", status_code=422
            )
        if now < clock.aware(row.confirm_after):  # type: ignore[arg-type]
            raise AluneError(
                "Bạn chờ hết đếm ngược rồi xác nhận nhé.", code="countdown", status_code=422
            )
        # bytes: compare_digest rejects a str that is not ASCII with a TypeError (a 500)
        sent = (body.confirm_code or "").encode()
        if not hmac.compare_digest(sent, (row.confirm_code or "").encode()):
            raise AluneError("Mã xác nhận chưa đúng.", code="wrong_code", status_code=422)
    if result.level in policy.pin.levels:
        pin.verify(db, ctx, body.pin)  # last check: a wrong PIN counts only on a full form

    _mark_done(db, row, now, body.reason_vi)
    row.level = result.level
    transaction = _execute(db, ctx, row, view)
    if result.level == "A":
        row.undo_until = now + timedelta(seconds=policy.undo_window_s)
    db.commit()
    message = {
        "transfer": f"Đã ghi nhận chuyển {format_vnd(row.amount)} (mô phỏng).",
        "piggy_deposit": f"Đã nạp {format_vnd(row.amount)} vào heo đất (mô phỏng).",
        "piggy_withdraw": f"Đã rút {format_vnd(row.amount)} từ heo đất về ví (mô phỏng).",
        "installment": "Đã ghi nhận đăng ký trả góp (mô phỏng).",
        "piggy_create": f"Đã tạo heo đất “{row.params.get('goal_name')}”, mục tiêu "
        f"{format_vnd(row.amount)}.",
    }[row.type]
    return ActionResult(action=to_schema(row), message_vi=message, transaction=transaction)


def cancel(db: Session, ctx: SessionContext, action_id: str) -> PendingAction:
    lock_session(db, ctx)
    row = _owned(db, ctx, action_id)
    if row.status != "pending":
        raise AluneError("Hành động này đã được xử lý rồi.", code="already_used", status_code=409)
    row.status = "cancelled"
    db.commit()
    return to_schema(row)


def undo(db: Session, ctx: SessionContext, action_id: str) -> PendingAction:
    lock_session(db, ctx)
    row = _owned(db, ctx, action_id)
    if row.status != "done" or row.level != "A" or row.undo_until is None:
        raise AluneError("Hành động này không hoàn tác được.", code="not_undoable", status_code=409)
    if clock.now() > clock.aware(row.undo_until):
        raise AluneError("Đã quá thời gian hoàn tác.", code="undo_expired", status_code=410)
    event = db.get(SessionEvent, row.event_id) if row.event_id else None
    if event is not None:
        view = load_view(db, ctx)
        piggy_id = event.payload.get("piggy_id")
        if event.kind == "piggy_deposit" and view.piggy(piggy_id).saved_amount < row.amount:
            raise AluneError(
                "Khoản này đã được rút khỏi heo đất nên không hoàn tác được nữa.",
                code="insufficient_piggy",
                status_code=422,
            )
        if event.kind == "piggy_create" and view.piggy(piggy_id).saved_amount != 0:
            raise AluneError(
                "Heo đất này đã có tiền nên không hoàn tác được nữa.",
                code="piggy_not_empty",
                status_code=422,
            )
        event.undone = True
    row.status = "undone"
    db.commit()
    return to_schema(row)
