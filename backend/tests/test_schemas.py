import pytest
from pydantic import ValidationError

from alune.schemas import ChatResponse, Evidence, PlanRequest, ScamResult


def test_chat_response_roundtrip() -> None:
    ev = Evidence(
        evidence_id="ev_feat_income_months_active",
        kind="feature",
        label_vi="6/6 tháng có thu nhập",
        value=6,
        unit="months",
        tx_ids=["tx_000812"],
    )
    resp = ChatResponse(
        conversation_id="c_1",
        answer_blocks=[
            {"text": "Bạn có thu nhập đều 6/6 tháng.", "evidence_ids": [ev.evidence_id]}
        ],
        recommendation={"type": "installment", "title_vi": "Trả góp 3 kỳ", "option_id": "opt_3"},
        evidence={ev.evidence_id: ev},
    )
    again = ChatResponse.model_validate_json(resp.model_dump_json())
    assert again == resp
    assert again.meta.fallback is False


def test_money_must_be_positive() -> None:
    with pytest.raises(ValidationError):
        PlanRequest(amount=0, item="laptop")


def test_scam_result_rejects_unknown_risk() -> None:
    with pytest.raises(ValidationError):
        ScamResult(check_id="sc_1", risk="extreme", score=0.9, scam_type="none", advice_vi="...")
