"""Spending insights for the chart page: forecast of the month, categories, unusual spending."""

from datetime import date

from fastapi import APIRouter

from alune import clock, insights
from alune import wallet as wallet_service
from alune.db import DbSession
from alune.schemas import InsightsResponse
from alune.sessions import CurrentSession

router = APIRouter(tags=["insights"])


@router.get("/insights", response_model=InsightsResponse)
def spending_insights(
    ctx: CurrentSession, db: DbSession, as_of: date | None = None
) -> InsightsResponse:
    """`as_of` (YYYY-MM-DD, not after today) replays an earlier day with only the
    transactions up to it."""
    return insights.build(wallet_service.load_view(db, ctx), clock.today(), as_of)
