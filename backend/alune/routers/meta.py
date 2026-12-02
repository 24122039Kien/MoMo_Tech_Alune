"""Endpoint hệ thống: health check."""

from fastapi import APIRouter

from alune import __version__, clock
from alune.config import get_settings
from alune.schemas import HealthResponse

router = APIRouter(tags=["meta"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        ok=True,
        version=__version__,
        ml_impl=get_settings().ml_impl,
        demo_today=clock.today(),
    )
