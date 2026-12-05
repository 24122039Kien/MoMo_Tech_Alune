"""
Comprehensive tests for AI Financial Assistant improvements:
- Spending analysis (category % shares sorted descending, daily/tx averages, current vs previous
  month, grounded income comparison, and no unfounded judgment when income data is missing).
- Purchase affordability & installment planning (below/at/over limit, high total assets vs low
  available balance, piggy bank funds not assumed spendable, existing installments, low income /
  negative cashflow, missing fee/interest disclaimer, known fee calculation, active savings goal
  impact).
"""

from dataclasses import replace
from datetime import UTC, date, datetime

from alune.credit_plan import Borrower, PlanningToolbox, financial_snapshot
from alune.llm.agents.composer import facts, recommend, recommended_option, template_blocks
from alune.llm.graph.state import TurnState
from alune.llm.tools import ToolResults
from alune.personas import by_user_id
from alune.schemas import FeatureValue, Transaction
from alune.spending import answer
from alune.wallet import WalletView


class _StubToolbox(PlanningToolbox):
    def __init__(self, borrower: Borrower):
        self._b = borrower

    def _user(self, user_id: str) -> Borrower:
        return self._b

    def _features(self, user_id: str) -> list[FeatureValue]:
        return [
            FeatureValue(
                name="income_min_6m",
                label_vi=f"Thu nhập tháng thấp nhất: {self._b.income_min:,}đ",
                value=self._b.income_min,
                unit="VND",
                controllable=False,
                tx_ids=[],
                evidence_id="ev_feat_income_min_6m",
            )
        ]


def _make_borrower(**overrides) -> Borrower:
    base = dict(
        name="An",
        balance=2_200_000,
        income_min=3_200_000,
        income_months=6,
        late_bills=0,
        negative_months=0,
        impulse_pct=12,
        piggy_deposits=10,
        tier="T1",
        pd=0.06,
        points=642,
        piggy_total=4_500_000,
        upcoming_bills=380_000,
        monthly_income_avg=4_300_000,
        monthly_expense_avg=3_350_000,
        existing_installments=0,
        active_goals=(("Laptop học tập", 4_500_000, 12_000_000),),
        fee_rate=None,
    )
    base.update(overrides)
    return Borrower(**base)


# ---------- 1. Purchase affordability & installment engine ----------


def test_below_limit_installment_includes_principal_only_disclaimer() -> None:
    tb = _StubToolbox(_make_borrower())
    dec = tb.decide("u_an", 1_800_000)
    plan = tb.plan_purchase("u_an", 1_800_000, "tai nghe")

    assert dec.data.status == "approve"
    inst = next(o for o in plan.data if o.option_id == "inst_3")
    assert inst.affordable is True
    assert inst.monthly_payment == 600_000
    assert inst.fee == 0
    ev = next(e for e in plan.evidence if e.evidence_id == inst.evidence_ids[0])
    assert "chưa gồm lãi suất" in ev.label_vi
    assert ev.detail["fee_rate_known"] is False


def test_equal_to_limit_rejected_when_exceeds_30pct_income_or_surplus() -> None:
    # Price 3,000,000 VND == T1 limit, but 3 installments = 1,000,000 VND/month
    # > 30% of 3,200,000 VND (960k)
    tb = _StubToolbox(_make_borrower())
    plan = tb.plan_purchase("u_an", 3_000_000, "tai nghe")
    inst = next(o for o in plan.data if o.option_id == "inst_3")
    assert inst.affordable is False


def test_over_limit_20m_never_recommends_impossible_17m_down_payment() -> None:
    # Case (3): 20M VND headphones, 3M limit, 2.2M available balance (1.82M after bills)
    tb = _StubToolbox(_make_borrower())
    dec = tb.decide("u_an", 20_000_000)
    plan = tb.plan_purchase("u_an", 20_000_000, "tai nghe")

    assert dec.data.status == "counter_offer"
    assert dec.data.min_down_payment == 17_000_000
    assert any("vượt số dư khả dụng" in r.text_vi for r in dec.data.reasons)

    inst = next(o for o in plan.data if o.option_id == "inst_3")
    assert inst.affordable is False
    # Recommended option must be save-first (snpl), NOT installment
    rec = recommended_option(dec.data, plan.data)
    assert rec is not None and rec.type == "snpl"


def test_high_total_assets_but_low_available_balance_never_spends_piggy() -> None:
    # Total assets 6.7M, but 5.2M is in piggy bank; only 1.5M available (1.12M after bills)
    b = _make_borrower(balance=1_500_000, piggy_total=5_200_000, upcoming_bills=380_000)
    snap = financial_snapshot(b)
    assert snap["total_assets"] == 6_700_000
    assert snap["spendable_cash"] == 1_120_000

    tb = _StubToolbox(b)
    plan = tb.plan_purchase("u_an", 1_800_000, "tai nghe")
    pay_now = next(o for o in plan.data if o.option_id == "pay_now")
    assert pay_now.affordable is False


def test_existing_installments_reduce_remaining_limit_and_affordability() -> None:
    # Existing installment obligation of 600k/month -> remaining limit 3M - 1.8M = 1.2M
    b = _make_borrower(existing_installments=600_000)
    snap = financial_snapshot(b)
    assert snap["remaining_limit"] == 1_200_000

    tb = _StubToolbox(b)
    # 1.8M item exceeds remaining limit 1.2M;
    # total monthly installments (400k + 600k) > 30% of min income
    plan = tb.plan_purchase("u_an", 1_800_000, "tai nghe")
    inst = next(o for o in plan.data if o.option_id == "inst_3")
    assert inst.affordable is False


def test_negative_cashflow_forces_save_first() -> None:
    b = _make_borrower(monthly_income_avg=2_500_000, monthly_expense_avg=2_700_000)
    tb = _StubToolbox(b)
    dec = tb.decide("u_an", 1_500_000)
    assert dec.data.status == "save_first"
    plan = tb.plan_purchase("u_an", 1_500_000, "tai nghe")
    assert all(o.type != "installment" for o in plan.data)


def test_known_installment_fee_is_calculated_transparently() -> None:
    b = _make_borrower(fee_rate=0.05)  # 5% fee
    tb = _StubToolbox(b)
    plan = tb.plan_purchase("u_an", 1_800_000, "tai nghe")
    inst = next(o for o in plan.data if o.option_id == "inst_3")
    assert inst.fee == 90_000
    assert inst.total_cost == 1_890_000
    assert inst.monthly_payment == 630_000
    ev = next(e for e in plan.evidence if e.evidence_id == inst.evidence_ids[0])
    assert ev.detail["fee_rate_known"] is True
    assert "đã gồm phí dự kiến" in ev.label_vi


def test_composer_exposes_financial_context_and_active_goal_impact() -> None:
    b = _make_borrower()
    tb = _StubToolbox(b)
    dec = tb.decide("u_an", 20_000_000)
    plan = tb.plan_purchase("u_an", 20_000_000, "tai nghe")

    results = ToolResults(
        decision=dec.data,
        options=plan.data,
        evidence={e.evidence_id: e for e in [*dec.evidence, *plan.evidence]},
    )
    state = TurnState(
        user_id="u_an",
        message="Tôi muốn mua tai nghe 20 triệu thì sao?",
        deadline=999999.0,
        results=results,
    )
    rec = recommend(results)
    f = facts(state, rec)

    assert "financial_context" in f
    assert f["financial_context"]["piggy_total"] == 4_500_000
    assert f["financial_context"]["active_goals"][0]["name"] == "Laptop học tập"

    blocks = template_blocks(state, rec)
    combined = " ".join(blk.text for blk in blocks)
    assert "Laptop học tập" in combined


# ---------- 2. Spending analysis (current vs previous month, % shares, incomplete data) ----------


def test_spending_analysis_includes_percentages_sorted_descending_and_averages() -> None:
    data = by_user_id("u_an")
    assert data is not None
    view = WalletView(data=data, events=[])

    ans = answer(view, "Tháng này mình chi nhiều nhất vào việc gì?", date(2026, 11, 30))
    assert ans is not None
    full_text = " ".join(b.text for b in ans.blocks)
    assert "trung bình" in full_text
    assert "%" in full_text
    assert "Tỷ trọng chi tiêu giảm dần" in full_text
    # Verify category evidence items are sorted descending
    cat_evs = [
        e
        for e in ans.evidence
        if e.evidence_id.startswith("ev_spend_")
        and "all" not in e.evidence_id
        and "rest" not in e.evidence_id
    ]
    amounts = [e.value for e in cat_evs]
    assert amounts == sorted(amounts, reverse=True)


def test_spending_distinguishes_previous_month_from_current_month() -> None:
    data = by_user_id("u_an")
    assert data is not None
    view = WalletView(data=data, events=[])

    cur = answer(view, "Tháng này mình chi bao nhiêu?", date(2026, 11, 30))
    prev = answer(view, "Tháng trước mình chi bao nhiêu?", date(2026, 11, 30))
    assert cur is not None and prev is not None
    assert "Tháng 11" in cur.blocks[0].text
    assert "Tháng 10" in prev.blocks[0].text


def test_spending_with_missing_income_does_not_judge_as_overspending() -> None:
    data = by_user_id("u_an")
    assert data is not None
    # Keep only November expense transactions, remove all income
    only_expenses = replace(
        data,
        transactions=[
            Transaction(
                tx_id="tx_only_1",
                ts=datetime(2026, 11, 10, 12, 0, tzinfo=UTC),
                amount=-120_000,
                category="food",
                counterparty="Cơm trưa",
                counterparty_type="merchant",
                note="",
            )
        ],
    )
    view = WalletView(data=only_expenses, events=[])
    ans = answer(view, "Tháng này mình chi nhiều nhất vào việc gì?", date(2026, 11, 30))
    assert ans is not None
    full_text = " ".join(b.text for b in ans.blocks)
    assert "Chưa có dữ liệu thu nhập" in full_text


def test_demo_persona_an_can_take_the_headphones_in_three_instalments() -> None:
    """flows.md E2E-AN: 1.8M VND in 3 installments is the main demo path; must stay affordable."""
    from alune.ml.toolbox import MLToolbox

    plan = MLToolbox().plan_purchase("u_an", 1_800_000, "tai nghe")
    inst = next(o for o in plan.data if o.option_id == "inst_3")
    assert inst.monthly_payment == 600_000
    assert inst.affordable is True


def test_a_category_question_is_not_compared_with_total_income() -> None:
    """Food spend against all income would call the rest "còn dư" and ignore other spending."""
    view = WalletView(data=by_user_id("u_an"), events=[])
    ans = answer(view, "Tháng này mình chi cho ăn uống bao nhiêu?", date(2026, 11, 30))
    assert ans is not None
    text = " ".join(b.text for b in ans.blocks)
    assert "thu nhập" not in text and "còn dư" not in text


def test_a_one_day_answer_has_no_daily_average_share_or_income_line() -> None:
    view = WalletView(data=by_user_id("u_an"), events=[])
    ans = answer(view, "Hôm nay mình chi bao nhiêu?", date(2026, 11, 30))
    assert ans is not None
    text = " ".join(b.text for b in ans.blocks)
    assert "/ngày" not in text and "(100%)" not in text and "thu nhập" not in text
