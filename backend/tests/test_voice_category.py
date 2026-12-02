"""A voice record takes its spending category from the category model (alune/ml/category)."""

from datetime import date

import pytest

from alune.ml.category.model import classify
from alune.voice_records import parse_record

TODAY = date(2026, 11, 30)


def test_without_the_saved_model_the_keyword_rules_still_work(monkeypatch) -> None:
    from alune.ml.category import model as category

    monkeypatch.setattr(category, "_model", lambda: None)
    assert classify("ăn phở") is None
    assert parse_record("ghi lại hôm nay ăn phở 40 nghìn", TODAY).category == "food"


@pytest.mark.parametrize(
    ("said", "category"),
    [
        ("ghi lại hôm nay ăn bún đậu mắm tôm 60 nghìn", "food"),
        ("mình chi 200 nghìn đóng quỹ lớp", "p2p_out"),
        ("vừa nạp 50 nghìn tiền wifi", "bill_phone"),
    ],
)
def test_a_voice_record_takes_its_category_from_the_model(said: str, category: str) -> None:
    assert parse_record(said, TODAY).category == category
