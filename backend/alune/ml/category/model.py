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

import json
import logging
import os
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from alune.ml.category.text import clean

ARTIFACTS = Path(__file__).resolve().parent / "artifacts"
MODEL_FILE, CONFIG_FILE = "category_model.joblib", "category_model.json"
MIN_CONFIDENCE = 0.5
# Set to a file path to keep one JSON line per prediction (read by mlops/drift.py). Unset: off
LOG_ENV = "CATEGORY_PREDICTION_LOG"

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


def warm_up() -> None:
    """Import scikit-learn and load the model at startup, so no user waits for it.

    Goes through probabilities(), not classify(): this is not traffic and must not be logged.
    """
    probabilities("an sang")


def classify(note: str) -> Guess | None:
    """The most likely category of a note, or None without a model or without words."""
    start = time.perf_counter()
    scores = probabilities(note)
    guess = None
    if scores:
        best = max(scores, key=scores.__getitem__)
        guess = Guess(best, scores[best])
    _record(note, guess, (time.perf_counter() - start) * 1000)
    return guess


def _record(note: str, guess: Guess | None, latency_ms: float) -> None:
    """What the model answered, never what the user wrote: the note is spending data.

    No answer is recorded too ("none"): a model missing on the server must show up here.
    """
    path = os.getenv(LOG_ENV)
    if not path:
        return
    line = {
        "ts": datetime.now(UTC).isoformat(timespec="seconds"),
        "label": guess.category if guess else "none",
        "confidence": round(guess.confidence, 3) if guess else None,
        "latency_ms": round(latency_ms, 2),
        "n_words": len(clean(note).split()),
    }
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(line) + "\n")
    except OSError:  # a full or read-only disk must not break the app
        log.warning("category prediction not logged", exc_info=True)
