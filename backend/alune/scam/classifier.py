"""
Scam Guard tier 2: the small model of notebooks/scam_sms (TF-IDF + logistic regression),
used when no LLM answers. Measured on the clean test split: precision 0.75, recall 0.92,
2 false alarms on 9 ordinary chat messages, so it never raises more than a medium risk.
"""

import json
import logging
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

logger = logging.getLogger("alune.scam")

ARTIFACTS = Path(__file__).resolve().parent / "artifacts"


@lru_cache
def _load() -> tuple[object, dict] | None:
    try:
        import joblib  # imported here: the app must start without scikit-learn

        config = json.loads((ARTIFACTS / "scam_classifier_config.json").read_text(encoding="utf-8"))
        return joblib.load(ARTIFACTS / "scam_classifier.joblib"), config
    except Exception:  # missing library, file or an unpicklable version: rules still work
        logger.warning("scam_classifier_unavailable", exc_info=True)
        return None


def normalize(text: str, config: dict) -> str:
    """The preprocessing the model was trained with (written in its config)."""
    text = unicodedata.normalize("NFC", text)
    text = re.sub(config["remove_before_rules"], " ", text, flags=re.IGNORECASE)
    for pattern, repl in config["normalization_rules"]:
        text = re.sub(pattern, repl, text, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", text).strip()


def score(text: str) -> tuple[float, bool] | None:
    """(probability of "scam or spam", above the high-recall threshold), None if unavailable."""
    loaded = _load()
    if loaded is None:
        return None
    model, config = loaded
    p = float(model.predict_proba([normalize(text, config)])[0, 1])
    return p, p >= config["threshold_high_recall"]
