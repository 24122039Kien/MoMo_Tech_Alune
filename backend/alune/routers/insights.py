"""Spending insights for the chart page: forecast of the month, categories, unusual spending.
The forecast model's own endpoints live here too: a forecast, its model card, instalment odds."""

from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from alune import clock, insights
from alune import wallet as wallet_service
from alune.db import DbSession
from alune.errors import AluneError
from alune.insights import affordability, forecast, money_vi, stats
from alune.schemas import ForecastCard, InsightsResponse, InstalmentOdds, SpendForecastResponse
from alune.sessions import CurrentSession

router = APIRouter(tags=["insights"])


@router.get("/insights", response_model=InsightsResponse)
def spending_insights(
    ctx: CurrentSession, db: DbSession, as_of: date | None = None
) -> InsightsResponse:
    """`as_of` (YYYY-MM-DD, not after today) replays an earlier day with only the
    transactions up to it."""
    return insights.build(wallet_service.load_view(db, ctx), clock.today(), as_of)


@router.get("/ml/forecast", response_model=SpendForecastResponse)
def spend_forecast(
    ctx: CurrentSession,
    db: DbSession,
    horizon: Annotated[int, Query(ge=3, le=30)] = 30,
    impl: Literal["stats", "lgbm"] | None = None,
) -> SpendForecastResponse:
    """Spending of the next `horizon` days (bills left out). `impl` picks a method to compare
    them live; without it, the one FORECAST_IMPL asks for."""
    today = clock.today()
    view = wallet_service.load_view(db, ctx)
    txs = stats.net_of_refunds([t for t in view.transactions() if stats.day_of(t) <= today])
    forecaster = forecast.forecaster_for(impl) if impl else forecast.get_forecaster()
    got = forecaster.forecast(txs, today, horizon)
    if got is None:
        raise AluneError(
            "Chưa đủ lịch sử chi tiêu để dự báo (cần khoảng 4 tuần).",
            code="forecast_unavailable",
            status_code=422,
        )
    return SpendForecastResponse(
        horizon=horizon,
        low=got.low,
        median=got.median,
        high=got.high,
        model=got.label,
        fallback_from=got.fallback_from,
        explain_vi=(
            f"{horizon} ngày tới bạn sẽ chi khoảng {money_vi(got.median)} (chưa tính hóa đơn); "
            f"7 trên 10 khả năng nằm trong {money_vi(got.low)} đến {money_vi(got.high)}."
        ),
    )


@router.get("/ml/forecast/card", response_model=ForecastCard)
def forecast_card(ctx: CurrentSession) -> ForecastCard:
    """The model card: what it was trained on, how well it did, and where it falls short."""
    return ForecastCard(**forecast.card(forecast.get_forecaster().name))


@router.get("/ml/instalment-odds", response_model=InstalmentOdds)
def instalment_odds(
    ctx: CurrentSession,
    db: DbSession,
    amount: Annotated[int, Query(gt=0, le=2_000_000_000)],
    months: Annotated[int, Query(ge=1, le=36)] = 3,
) -> InstalmentOdds:
    """How likely each month still has the instalment left. An advice: the 30% cap on income
    (credit_plan.py) is the rule that decides."""
    today = clock.today()
    view = wallet_service.load_view(db, ctx)
    txs = [t for t in view.transactions() if stats.day_of(t) <= today]
    until = today + timedelta(days=affordability.HORIZON)
    bills = sum(b.amount for b in view.upcoming_bills(today) if b.due_date <= until)
    return affordability.odds(txs, today, bills, amount, months, forecast.get_forecaster())
