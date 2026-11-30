"""Voice transfer: what the user said -> a transfer draft (alune/voice.py)."""

from fastapi import APIRouter

from alune import voice
from alune.db import DbSession
from alune.schemas import VoiceContact, VoiceDraft, VoiceParseRequest
from alune.sessions import CurrentSession
from alune.wallet import load_view

router = APIRouter(prefix="/voice", tags=["voice"])


@router.post("/parse", response_model=VoiceDraft)
def parse(body: VoiceParseRequest, ctx: CurrentSession, db: DbSession) -> VoiceDraft:
    """Fills the transfer form only. Scam Guard, levels A-D and the PIN still apply."""
    return voice.parse(body.text, voice.contacts(load_view(db, ctx)))


@router.get("/contacts", response_model=list[VoiceContact])
def contacts(ctx: CurrentSession, db: DbSession) -> list[VoiceContact]:
    """The demo contact book the parser matches names against."""
    book = voice.contacts(load_view(db, ctx))
    return [VoiceContact(name=c.name, account=c.account) for c in book]
