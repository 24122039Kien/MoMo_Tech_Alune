"""
Which spending category does a note belong to? A small text classifier.

Character n-grams of the note (no diacritics, no amount) go through TF-IDF into a logistic
regression. Character n-grams cope with what a student really types: "an trua com tam",
"tra sua 35k", a brand it has never seen that shares letters with one it has.

The model is trained once by scripts/train_category.py and saved in artifacts/; the app only
loads it. Without the artifact (or scikit-learn) it answers nothing and callers keep their
keyword rules. Below MIN_CONFIDENCE the guess is marked as not sure, so the user is asked to
check it; it is still the guess to show: on data/category/eval.csv the model's unsure guesses
are right more often than the keyword rules (scripts/eval_category.py).
"""

import logging
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from alune.ml.category.text import clean

ARTIFACTS = Path(__file__).resolve().parent / "artifacts"
MODEL_FILE, CONFIG_FILE = "category_model.joblib", "category_model.json"
MIN_CONFIDENCE = 0.5

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Guess:
    category: str
    confidence: float

    @property
    def sure(self) -> bool:
        return self.confidence >= MIN_CONFIDENCE


@lru_cache
def _model() -> Any | None:
    try:
        import joblib  # imported here: the app must start without scikit-learn

        return joblib.load(ARTIFACTS / MODEL_FILE)
    except Exception:  # noqa: BLE001 - a missing model falls back to the rules, never crashes
        log.warning("category model not loaded; keyword rules only", exc_info=True)
        return None


def probabilities(note: str) -> dict[str, float]:
    """Every category with its probability; empty when there is no model or no words."""
    model, text = _model(), clean(note)
    if model is None or not text:
        return {}
    row = model.predict_proba([text])[0]
    return {str(c): float(p) for c, p in zip(model.classes_, row, strict=True)}


def classify(note: str) -> Guess | None:
    """The most likely category of a note, or None without a model or without words."""
    scores = probabilities(note)
    if not scores:
        return None
    best = max(scores, key=scores.__getitem__)
    return Guess(best, scores[best])
