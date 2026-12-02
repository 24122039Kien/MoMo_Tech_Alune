"""
The spending-category model (alune/ml/category): the saved model matches the data it claims to
be trained on, it never saw the test notes, it beats the keyword rules on them, and the voice
records use it. The full evaluation is scripts/eval_category.py.
"""

import csv
import json
from pathlib import Path

import pytest
import sklearn

from alune.ml.category.model import ARTIFACTS, CONFIG_FILE, MIN_CONFIDENCE, classify
from alune.ml.category.text import clean, fold
from alune.voice_records import _EXPENSE
from scripts.train_category import EVAL_CSV, TRAIN_CSV, sha256, training_set
from tests.category_holdout import CASES

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ARTIFACTS / CONFIG_FILE).read_text(encoding="utf-8"))

with EVAL_CSV.open(encoding="utf-8", newline="") as f:
    EVAL = list(csv.DictReader(f))


def rules(note: str) -> str:
    return next((c for c, pattern in _EXPENSE if pattern.search(note.lower())), "other")


def model(note: str) -> str:
    guess = classify(note)
    return guess.category if guess else "other"


def accuracy(method, cases) -> float:
    return sum(method(note) == label for note, label in cases) / len(cases)


EVAL_CASES = [(row["note"], row["label"]) for row in EVAL]


def test_the_saved_model_was_trained_on_the_data_in_the_repo() -> None:
    """Change the data or the phrases, and this fails until train_category.py runs again."""
    assert CONFIG["train_csv_sha256"] == sha256(TRAIN_CSV)
    assert CONFIG["eval_csv_sha256"] == sha256(EVAL_CSV)
    assert CONFIG["phrases_sha256"] == sha256(ROOT / "alune" / "ml" / "category" / "data.py")
    assert CONFIG["holdout_sha256"] == sha256(ROOT / "tests" / "category_holdout.py")
    assert CONFIG["sklearn"] == sklearn.__version__


def test_no_test_note_is_in_the_training_set() -> None:
    trained = set(training_set()[0])
    tested = {clean(note) for note, _ in EVAL_CASES + CASES}
    assert trained.isdisjoint(tested)


def test_the_eval_set_is_well_formed() -> None:
    labels = set(CONFIG["labels"])
    assert len(EVAL) == 300 and len({row["note"] for row in EVAL}) == 300
    assert {row["label"] for row in EVAL} == labels and {row["label_b"] for row in EVAL} <= labels


# Floors a few points under the measured numbers (eval_category.py): they catch a model that
# got worse, not prove how good it is
@pytest.mark.parametrize(("cases", "floor"), [(EVAL_CASES, 0.85), (CASES, 0.85)])
def test_the_model_beats_the_keyword_rules_on_notes_it_never_saw(cases, floor) -> None:
    assert accuracy(model, cases) >= floor
    assert accuracy(model, cases) >= accuracy(rules, cases) + 0.2


def test_every_category_is_found_at_least_three_times_out_of_four() -> None:
    for label in CONFIG["labels"]:
        notes = [note for note, lab in EVAL_CASES if lab == label]
        assert sum(model(n) == label for n in notes) / len(notes) >= 0.75, label


@pytest.mark.parametrize(
    ("note", "expected"),
    [
        ("an trua com tam 35k", "food"),  # no diacritics, with an amount
        ("Trà sữa 45.000đ", "food"),
        ("đổ xăng 1tr2", "transport"),
        ("tiền điện tháng 11", "bill_utility"),
        ("đóng học phí", "tuition"),
    ],
)
def test_the_amount_and_the_diacritics_do_not_change_the_answer(note: str, expected: str) -> None:
    guess = classify(note)
    assert guess is not None and guess.category == expected and guess.sure


def test_an_empty_note_gets_no_guess_and_a_vague_one_is_not_sure() -> None:
    assert classify("") is None and classify("35k") is None
    guess = classify("zzzz qqqq")
    assert guess is not None and guess.confidence < 1.0
    assert (guess.confidence >= MIN_CONFIDENCE) is guess.sure


def test_folding_handles_the_letter_d_with_a_stroke() -> None:
    assert fold("Đóng học phí") == "dong hoc phi"
    assert clean("nạp 50k, 1tr2 và 30.000đ") == "nap va"
