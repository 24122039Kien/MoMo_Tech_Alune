"""Voice transfer: what the user said -> a transfer draft (alune/voice.py)."""

from fastapi import APIRouter, Response

from alune import clock, tts, voice, voice_records
from alune.db import DbSession
from alune.errors import AluneError
from alune.schemas import (
    VoiceBatchDraft,
    VoiceContact,
    VoiceDraft,
    VoiceEngine,
    VoiceParseRequest,
    VoiceRecordDraft,
    VoiceSpeakRequest,
)
from alune.sessions import CurrentSession
from alune.wallet import load_view

router = APIRouter(prefix="/voice", tags=["voice"])


@router.post("/parse", response_model=VoiceDraft)
def parse(body: VoiceParseRequest, ctx: CurrentSession, db: DbSession) -> VoiceDraft:
    """Fills the transfer form only. Scam Guard, levels A-D and the PIN still apply."""
    return voice.parse(body.text, voice.contacts(load_view(db, ctx)))


@router.post("/parse-many", response_model=VoiceBatchDraft)
def parse_many(body: VoiceParseRequest, ctx: CurrentSession, db: DbSession) -> VoiceBatchDraft:
    """One sentence, one or more people: a draft each. Send them with POST /api/actions/batch."""
    return voice.parse_many(body.text, voice.contacts(load_view(db, ctx)))


@router.post("/record", response_model=VoiceRecordDraft)
def record(body: VoiceParseRequest, ctx: CurrentSession) -> VoiceRecordDraft:
    """A draft to confirm; saving it is POST /api/transactions."""
    return voice_records.parse_record(body.text, clock.today())


@router.get("/contacts", response_model=list[VoiceContact])
def contacts(ctx: CurrentSession, db: DbSession) -> list[VoiceContact]:
    """The demo contact book the parser matches names against."""
    book = voice.contacts(load_view(db, ctx))
    return [VoiceContact(name=c.name, account=c.account) for c in book]


@router.get("/speech", response_model=VoiceEngine)
def speech_engine(ctx: CurrentSession) -> VoiceEngine:
    """Who reads the read-back aloud: the server (VieNeu-TTS) or the browser."""
    return VoiceEngine(engine="vieneu" if tts.enabled() else "browser")


@router.post(
    "/speech",
    response_class=Response,
    responses={200: {"content": {"audio/wav": {}}}},
)
def speak(body: VoiceSpeakRequest, ctx: CurrentSession) -> Response:
    """The sentence as a WAV file. 503 when VieNeu is off: the browser reads it instead."""
    audio = tts.speak(body.text)
    if audio is None:
        raise AluneError(
            "Máy chủ chưa bật giọng đọc VieNeu, trình duyệt sẽ tự đọc.",
            code="tts_unavailable",
            status_code=503,
        )
    return Response(content=audio, media_type="audio/wav", headers={"Cache-Control": "no-store"})
