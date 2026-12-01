"""
The assistant: chat (the agent graph), credit, plan and Scam Guard (implementation_plan.md
3.6, flows.md 4 and 10). The user is always the one of the session, never a client header.
"""

import json
import os
import re
import time
from pathlib import Path
from typing import Literal

import httpx
from dotenv import dotenv_values
from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from alune import chat as chat_service
from alune.config import get_settings
from alune.db import DbSession
from alune.llm.agents.composer import recommended_option
from alune.llm.agents.subagents import NEXT_TIER
from alune.llm.graph.build import get_orchestrator
from alune.personas import by_persona_id
from alune.scam import guard
from alune.schemas import (
    ChatRequest,
    ChatResponse,
    CreditResponse,
    CreditResult,
    Evidence,
    PlanRequest,
    PlanResponse,
    ScamCheckRequest,
    ScamResult,
    WhatIfPath,
)
from alune.sessions import CurrentSession

router = APIRouter(tags=["assistant"])

SCAM_CHECK_DEADLINE_S = 12.0
EMPTY_SCAM_RESULT = ScamResult(
    check_id="sc_empty",
    risk="low",
    score=0.0,
    scam_type="none",
    advice_vi=(
        "Chưa thấy dấu hiệu lừa đảo rõ ràng, nhưng vẫn kiểm tra kỹ người nhận trước khi chuyển."
    ),
)


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    ctx: CurrentSession,
    db: DbSession,
) -> ChatResponse:
    orchestrator = get_orchestrator()
    conversation_id, message = await run_in_threadpool(
        chat_service.prepare, db, ctx, body.conversation_id, body.message
    )
    history = await run_in_threadpool(chat_service.load_history, db, conversation_id)
    own_money = await run_in_threadpool(
        chat_service.answer_spending, db, ctx, conversation_id, message, body.language
    )
    if own_money is not None:
        await run_in_threadpool(
            chat_service.remember_turn, db, conversation_id, body.message, own_money.answer_blocks
        )
        return own_money
    persona = by_persona_id(ctx.persona_id)
    message = chat_service.contextualize(history, message)
    outcome = await orchestrator.run(
        ctx.user_id,
        message,
        conversation_id,
        history,
        persona.persona.display_name if persona else None,
        body.language,
    )
    outcome.response.pending_action = await run_in_threadpool(
        chat_service.finish, db, ctx, conversation_id, message, outcome, orchestrator.toolbox
    )
    await run_in_threadpool(
        chat_service.remember_turn,
        db,
        conversation_id,
        body.message,
        outcome.response.answer_blocks,
    )
    return outcome.response


@router.get("/credit", response_model=CreditResponse)
async def credit(ctx: CurrentSession) -> CreditResponse:
    toolbox = get_orchestrator().toolbox
    result = (await run_in_threadpool(toolbox.score_user, ctx.user_id)).data
    paths = []
    if target := NEXT_TIER.get(result.tier):
        paths = (await run_in_threadpool(toolbox.what_if, ctx.user_id, target)).data
    return CreditResponse(**result.model_dump(), what_if_next=paths)


class CreditReadinessResponse(BaseModel):
    """The shape the web app (web/lib/api.ts) reads; same data as /credit plus evidence."""

    user_id: str
    credit: CreditResult
    what_if: list[WhatIfPath] = Field(default_factory=list)
    evidence: dict[str, Evidence] = Field(default_factory=dict)


@router.get("/credit/readiness", response_model=CreditReadinessResponse)
async def credit_readiness(ctx: CurrentSession, db: DbSession) -> CreditReadinessResponse:
    toolbox = get_orchestrator().toolbox
    score = await run_in_threadpool(toolbox.score_user, ctx.user_id)
    outputs = [score]
    if target := NEXT_TIER.get(score.data.tier):
        outputs.append(await run_in_threadpool(toolbox.what_if, ctx.user_id, target))
    evidence = {e.evidence_id: e for out in outputs for e in out.evidence}
    # The credit screen opens these with GET /api/evidence/{id}: keep them for the session,
    # as the chat does, or a factor opened before any chat is a 404
    await run_in_threadpool(chat_service.remember_evidence, db, ctx, list(evidence.values()))
    return CreditReadinessResponse(
        user_id=ctx.user_id,
        credit=score.data,
        what_if=outputs[1].data if len(outputs) > 1 else [],
        evidence=evidence,
    )


@router.post("/plan", response_model=PlanResponse)
async def plan(body: PlanRequest, ctx: CurrentSession) -> PlanResponse:
    toolbox = get_orchestrator().toolbox
    decision = (await run_in_threadpool(toolbox.decide, ctx.user_id, body.amount)).data
    options = (
        await run_in_threadpool(toolbox.plan_purchase, ctx.user_id, body.amount, body.item)
    ).data
    best = recommended_option(decision, options)
    return PlanResponse(
        decision=decision,
        options=options,
        recommended_option_id=best.option_id if best else None,
    )


@router.post("/scam/check", response_model=ScamResult)
async def scam_check(
    body: ScamCheckRequest,
    ctx: CurrentSession,
    db: DbSession,
) -> ScamResult:
    text = (body.text or "").strip()  # only the message: names gave false positives
    if not text.strip():
        return EMPTY_SCAM_RESULT  # the web app shows this as a hint, not an error
    found = await run_in_threadpool(guard.scam_check, text)
    result: ScamResult = found.data
    if result.risk != "high":  # tier 1 already sure of a scam: no model call needed
        deadline = time.monotonic() + SCAM_CHECK_DEADLINE_S
        result = (await guard.review(get_orchestrator().llm, deadline, text, found)).data
    if result.risk != "low":
        quoted = f"{text} {body.recipient_account or ''}"
        await run_in_threadpool(chat_service.record_scam, db, ctx, result, quoted)
    return result


# ---------- AI Scan Hóa đơn / Ảnh giao dịch (Gemini Vision + fallback) ----------

ALLOWED_CATEGORIES = {
    "income_parttime",
    "income_family",
    "bill_phone",
    "bill_utility",
    "tuition",
    "food",
    "shopping",
    "entertainment",
    "transport",
    "p2p_in",
    "p2p_out",
    "other",
}


_VISION_TYPES = frozenset({"image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"})


class ReceiptScanRequest(BaseModel):
    image_base64: str = Field(min_length=20, max_length=8_000_000)
    mime_type: str = Field(default="image/jpeg", max_length=64)
    filename: str | None = Field(default=None, max_length=200)


class ReceiptScanResponse(BaseModel):
    kind: Literal["expense", "income"] = "expense"
    amount: int = 0
    counterparty: str
    category: str = "other"
    note: str = ""
    items: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.85, ge=0, le=1)
    source: Literal["gemini_vision", "demo_ocr"] = "demo_ocr"


def _first_gemini_key() -> str | None:
    """Đọc key Gemini từ file backend/.env lẫn os.environ.

    Hỗ trợ GEMINI_API_KEY_1..10 và GEMINI_API_KEY.
    """
    env_path = Path(__file__).resolve().parents[2] / ".env"
    merged: dict[str, str] = {}
    if env_path.is_file():
        merged.update({k: v for k, v in dotenv_values(env_path).items() if v})
    merged.update({k: v for k, v in os.environ.items() if v})

    candidate_names = [
        *(f"GEMINI_API_KEY_{i}" for i in range(1, 11)),
        "GEMINI_API_KEY",
        "GEMINI_API_KEYS",
    ]
    for name in candidate_names:
        raw = merged.get(name, "")
        for part in raw.split(","):
            key = part.strip()
            if key:
                return key
    return None


def _demo_scan_fallback(filename: str | None) -> ReceiptScanResponse:
    name = (filename or "").lower()
    if any(k in name for k in ("cafe", "coffee", "tra", "highlands", "phuc")):
        return ReceiptScanResponse(
            kind="expense",
            amount=55_000,
            counterparty="Quán Cà Phê",
            category="food",
            note="Quét từ ảnh hóa đơn (mô phỏng OCR — thêm GEMINI_API_KEY để đọc ảnh thật)",
            items=["Trà đào cam sả · 45.000đ", "Phụ thu đá/ly · 10.000đ"],
            confidence=0.82,
            source="demo_ocr",
        )
    if any(k in name for k in ("grab", "be", "xang", "xe", "transport")):
        return ReceiptScanResponse(
            kind="expense",
            amount=38_000,
            counterparty="Grab / Di chuyển",
            category="transport",
            note="Quét từ ảnh chuyến đi (mô phỏng OCR)",
            items=["Cước di chuyển · 38.000đ"],
            confidence=0.84,
            source="demo_ocr",
        )
    if any(k in name for k in ("dien", "nuoc", "bill", "viettel", "mang")):
        return ReceiptScanResponse(
            kind="expense",
            amount=150_000,
            counterparty="Hóa đơn Điện nước",
            category="bill_utility",
            note="Quét từ ảnh hóa đơn định kỳ (mô phỏng OCR)",
            items=["Tiền điện nước tháng · 150.000đ"],
            confidence=0.86,
            source="demo_ocr",
        )
    if any(k in name for k in ("luong", "income", "nhan", "chuyen")):
        return ReceiptScanResponse(
            kind="income",
            amount=500_000,
            counterparty="Nhận chuyển khoản",
            category="p2p_in",
            note="Quét từ ảnh biến động số dư (mô phỏng OCR)",
            items=["Giao dịch nhận tiền · +500.000đ"],
            confidence=0.8,
            source="demo_ocr",
        )
    return ReceiptScanResponse(
        kind="expense",
        amount=125_000,
        counterparty="Hóa đơn mua sắm",
        category="food",
        note=(
            "Quét từ ảnh hóa đơn (mô phỏng OCR — cấu hình GEMINI_API_KEY để đọc chính xác "
            "nội dung ảnh)"
        ),
        items=["Món chính · 95.000đ", "Đồ uống · 30.000đ"],
        confidence=0.78,
        source="demo_ocr",
    )


async def _scan_with_gemini(
    api_key: str, image_b64: str, mime_type: str
) -> ReceiptScanResponse | None:
    prompt = (
        "Bạn là trợ lý OCR hóa đơn và ảnh chụp màn hình giao dịch ngân hàng/ví điện tử Việt Nam. "
        "Hãy đọc ảnh và trả về DUY NHẤT một JSON object hợp lệ (không markdown) với các trường:\n"
        '{"kind": "expense" hoặc "income", '
        '"amount": số nguyên VND (ví dụ 65000), '
        '"counterparty": tên cửa hàng/người gửi/người nhận ngắn gọn, '
        '"category": một trong ["food","shopping","transport","entertainment",'
        '"bill_utility","bill_phone","tuition","p2p_in","p2p_out","income_parttime",'
        '"income_family","other"], '
        '"note": tóm tắt ngắn gọn nội dung hóa đơn, '
        '"items": danh sách tối đa 4 dòng món hàng hoặc chi tiết ngắn, '
        '"confidence": số thực từ 0 đến 1}.'
    )
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": mime_type, "data": image_b64}},
                ]
            }
        ],
        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
    }
    for model in ("gemini-2.5-flash", "gemini-2.0-flash"):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                res = await client.post(
                    url,
                    json=payload,
                    headers={"x-goog-api-key": api_key},
                )
                if res.status_code != 200:
                    continue
                body = res.json()
            parts = body["candidates"][0]["content"]["parts"]
            raw_text = "".join(p.get("text", "") for p in parts).strip()
            raw_text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text, flags=re.IGNORECASE)
            parsed = json.loads(raw_text)
            kind = "income" if parsed.get("kind") == "income" else "expense"
            amount = max(0, int(round(float(parsed.get("amount") or 0))))
            cat = str(parsed.get("category") or "other")
            if cat not in ALLOWED_CATEGORIES:
                cat = "other"
            items = [str(x)[:80] for x in (parsed.get("items") or [])][:5]
            conf = max(0.0, min(1.0, float(parsed.get("confidence") or 0.85)))
            return ReceiptScanResponse(
                kind=kind,
                amount=amount,
                counterparty=str(parsed.get("counterparty") or "Hóa đơn").strip()[:80],
                category=cat,
                note=str(parsed.get("note") or "").strip()[:160],
                items=items,
                confidence=round(conf, 2),
                source="gemini_vision",
            )
        except Exception:
            continue
    return None


@router.post("/receipt/scan", response_model=ReceiptScanResponse)
async def scan_receipt(req: ReceiptScanRequest, ctx: CurrentSession) -> ReceiptScanResponse:
    # Cắt bỏ tiền tố data:image/...;base64, nếu client gửi kèm
    raw_b64 = req.image_base64.split(",", 1)[-1].strip()
    api_key = _first_gemini_key()
    # Only the image types Gemini reads: any other string is not sent on to the provider
    readable = req.mime_type in _VISION_TYPES
    if api_key and readable and not get_settings().llm_disabled:
        result = await _scan_with_gemini(api_key, raw_b64, req.mime_type)
        if result is not None and result.amount > 0:
            return result
    return _demo_scan_fallback(req.filename)
