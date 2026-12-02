"""A transfer read from a photo or a pasted message (alune/transfer_scan.py, K2)."""

from fastapi import APIRouter

from alune import transfer_scan
from alune.db import DbSession
from alune.llm.graph.build import get_orchestrator
from alune.schemas import TransferScanRequest, TransferScanResponse
from alune.sessions import CurrentSession

router = APIRouter(prefix="/transfer", tags=["actions"])


@router.post("/scan", response_model=TransferScanResponse)
async def scan(
    body: TransferScanRequest,
    ctx: CurrentSession,
    db: DbSession,
) -> TransferScanResponse:
    """The fields AI read, each with a confidence, and the transfer waiting for confirmation.

    Never moves money: the action is pending (B, C) or blocked (D) until the user confirms it
    with POST /api/actions/{id}/confirm.
    """
    orchestrator = get_orchestrator()
    return await transfer_scan.scan(db, ctx, body, orchestrator.toolbox, orchestrator.llm)
