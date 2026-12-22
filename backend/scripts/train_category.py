"""
Train the spending-category model once and save it next to the code.

    python scripts/train_category.py

Reads data/category/train.csv plus the phrase list in alune/ml/category/data.py, drops every
training note that also appears in a test set (data/category/eval.csv or
tests/category_holdout.py, after clean-up), fits TF-IDF on
character n-grams + logistic regression and writes:

    alune/ml/category/artifacts/category_model.joblib
    alune/ml/category/artifacts/category_model.json   (versions, sizes, hashes of the data)

The app only loads these files; it never trains. tests/test_category_model.py fails when the
training data changed but the model was not trained again.
"""

import csv
import hashlib
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import joblib  # noqa: E402
import sklearn  # noqa: E402
from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.pipeline import Pipeline  # noqa: E402

from alune.ml.category.data import phrases  # noqa: E402
from alune.ml.category.model import ARTIFACTS, CONFIG_FILE, MODEL_FILE  # noqa: E402
from alune.ml.category.text import clean  # noqa: E402
from tests.category_holdout import CASES  # noqa: E402

DATA = ROOT / "data" / "category"
TRAIN_CSV, EVAL_CSV = DATA / "train.csv", DATA / "eval.csv"
SEED = 0


def read(path: Path) -> list[tuple[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return [(row["note"], row["label"]) for row in csv.DictReader(f)]


def sha256(path: Path) -> str:
    """Hash of the text, the same on Windows (CRLF) and Linux (LF) checkouts."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def training_set() -> tuple[list[str], list[str], dict]:
    """Unique (clean text, label) pairs; a text with two labels keeps the most common one."""
    held_out = {clean(note) for note, _ in read(EVAL_CSV) + CASES}
    texts, labels = phrases()
    rows = read(TRAIN_CSV) + list(zip(texts, labels, strict=True))
    votes: dict[str, Counter] = {}
    for note, label in rows:
        text = clean(note)
        if text and text not in held_out:
            votes.setdefault(text, Counter())[label] += 1
    pairs = sorted((text, counts.most_common(1)[0][0]) for text, counts in votes.items())
    stats = {
        "rows_read": len(rows),
        "unique_texts": len(pairs),
        "dropped_as_in_eval": sum(1 for n, _ in rows if clean(n) in held_out),
        "texts_with_conflicting_labels": sum(1 for c in votes.values() if len(c) > 1),
        "per_label": dict(sorted(Counter(label for _, label in pairs).items())),
    }
    return [t for t, _ in pairs], [label for _, label in pairs], stats


def build() -> Pipeline:
    return Pipeline(
        [
            ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)),
            ("lr", LogisticRegression(C=10.0, max_iter=2000, random_state=SEED)),
        ]
    )


def main() -> None:
    texts, labels, stats = training_set()
    model = build().fit(texts, labels)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, ARTIFACTS / MODEL_FILE)
    evaluation = read(EVAL_CSV)
    guesses = model.predict([clean(note) for note, _ in evaluation])
    config = {
        "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "sklearn": sklearn.__version__,
        "labels": [str(c) for c in model.classes_],
        "train_csv_sha256": sha256(TRAIN_CSV),
        "eval_csv_sha256": sha256(EVAL_CSV),
        "phrases_sha256": sha256(ROOT / "alune" / "ml" / "category" / "data.py"),
        "holdout_sha256": sha256(ROOT / "tests" / "category_holdout.py"),
        "params": {"ngram_range": [2, 5], "analyzer": "char_wb", "C": 10.0, "seed": SEED},
        # mlops/gate.py fails when the saved model no longer reaches this score
        "eval_accuracy": sum(g == label for g, (_, label) in zip(guesses, evaluation, strict=True))
        / len(evaluation),
        **stats,
    }
    (ARTIFACTS / CONFIG_FILE).write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
