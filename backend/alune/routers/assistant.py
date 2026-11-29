"""API endpoints chính kết nối Frontend với LLM Orchestrator, Scam Guard và ML/Demo Toolbox."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Literal

import httpx
from dotenv import dotenv_values
from fastapi import APIRouter, Header
from pydantic import BaseModel, Field

from alune.config import get_settings
from alune.demo.toolbox import USERS
from alune.llm.graph.build import get_orchestrator
from alune.llm.providers.registry import get_gateway
from alune.scam.guard import review as review_scam_guard
from alune.scam.guard import scam_check as run_scam_guard
from alune.schemas import (
    ChatRequest,
    ChatResponse,
    CreditResult,
    Evidence,
    PlanRequest,
    PlanResponse,
    ScamCheckRequest,
    ScamResult,
    Tier,
    WhatIfPath,
)

router = APIRouter(tags=["assistant"])


def _resolve_user_id(x_user_id: str | None) -> str:
    """Map user_id về một demo user hợp lệ khi dùng DemoToolbox."""
    if x_user_id and x_user_id in USERS:
        return x_user_id
    return "u_an"


class CreditReadinessResponse(BaseModel):
    user_id: str
    credit: CreditResult
    what_if: list[WhatIfPath] = Field(default_factory=list)
    evidence: dict[str, Evidence] = Field(default_factory=dict)


@router.post("/chat", response_model=ChatResponse)
async def chat(
    req: ChatRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
) -> ChatResponse:
    user_id = _resolve_user_id(x_user_id)
    orchestrator = get_orchestrator()
    return await orchestrator.run_turn(user_id, req.message, req.conversation_id)


@router.post("/scam/check", response_model=ScamResult)
async def scam_check(req: ScamCheckRequest) -> ScamResult:
    raw_text = (req.text or "").strip()
    if not raw_text:
        return ScamResult(
            check_id="sc_empty",
            risk="low",
            score=0.0,
            scam_type="none",
            signals=[],
            advice_vi="Chưa thấy dấu hiệu lừa đảo rõ ràng, nhưng vẫn kiểm tra kỹ người nhận trước khi chuyển.",
            safe_alternatives=[],
            evidence_ids=[],
        )
    tier1 = run_scam_guard(raw_text)
    if tier1.data.risk == "high":
        return tier1.data
    final = await review_scam_guard(get_gateway(), None, raw_text, tier1)
    return final.data


@router.post("/plan", response_model=PlanResponse)
def plan_purchase(
    req: PlanRequest,
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
) -> PlanResponse:
    user_id = _resolve_user_id(x_user_id)
    toolbox = get_orchestrator().toolbox
    decision_out = toolbox.decide(user_id, req.amount)
    plan_out = toolbox.plan_purchase(user_id, req.amount, req.item)
    return PlanResponse(decision=decision_out.data, options=plan_out.data)


@router.get("/credit/readiness", response_model=CreditReadinessResponse)
def credit_readiness(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
) -> CreditReadinessResponse:
    user_id = _resolve_user_id(x_user_id)
    toolbox = get_orchestrator().toolbox
    score_out = toolbox.score_user(user_id)
    credit: CreditResult = score_out.data

    target_tier: Tier = "T1" if credit.tier == "T0" else "T2"
    what_if_out = toolbox.what_if(user_id, target_tier)

    evidence = {e.evidence_id: e for e in [*score_out.evidence, *what_if_out.evidence]}
    return CreditReadinessResponse(
        user_id=user_id,
        credit=credit,
        what_if=what_if_out.data,
        evidence=evidence,
    )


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
    """Đọc key Gemini từ cả file backend/.env lẫn os.environ (hỗ trợ GEMINI_API_KEY_1..10 và GEMINI_API_KEY)."""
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
        note="Quét từ ảnh hóa đơn (mô phỏng OCR — cấu hình GEMINI_API_KEY để đọc chính xác nội dung ảnh)",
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
        '"category": một trong ["food","shopping","transport","entertainment","bill_utility","bill_phone","tuition","p2p_in","p2p_out","income_parttime","income_family","other"], '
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
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent"
        )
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
async def scan_receipt(req: ReceiptScanRequest) -> ReceiptScanResponse:
    # Cắt bỏ tiền tố data:image/...;base64, nếu client gửi kèm
    raw_b64 = req.image_base64.split(",", 1)[-1].strip()
    api_key = _first_gemini_key()
    if api_key and not get_settings().llm_disabled:
        result = await _scan_with_gemini(api_key, raw_b64, req.mime_type)
        if result is not None and result.amount > 0:
            return result
    return _demo_scan_fallback(req.filename)
