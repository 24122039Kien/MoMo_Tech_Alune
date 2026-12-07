"""The data and the candidate models every MLOps script uses."""

import random

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from alune.ml.category.data import EXTRA, ITEMS
from alune.ml.category.text import clean
from scripts.train_category import EVAL_CSV, SEED, read, training_set

__all__ = ["CONFIGS", "bootstrap_difference", "build", "eval_set", "groups", "training_set"]

# Name -> what changes from the model the app ships ("baseline")
CONFIGS: dict[str, dict] = {
    "baseline": {"analyzer": "char_wb", "ngram_range": (2, 5), "C": 10.0},
    "short-ngrams": {"analyzer": "char_wb", "ngram_range": (2, 3), "C": 10.0},
    "strong-regularisation": {"analyzer": "char_wb", "ngram_range": (2, 5), "C": 1.0},
    "words": {"analyzer": "word", "ngram_range": (1, 2), "C": 10.0},
}


def build(analyzer: str, ngram_range: tuple[int, int], C: float) -> Pipeline:
    return Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(analyzer=analyzer, ngram_range=ngram_range, sublinear_tf=True),
            ),
            ("lr", LogisticRegression(C=C, max_iter=2000, random_state=SEED)),
        ]
    )


def eval_set() -> tuple[list[str], list[str]]:
    rows = read(EVAL_CSV)
    return [clean(note) for note, _ in rows], [label for _, label in rows]


def groups(texts: list[str]) -> list[str]:
    """The item each note is about, so that all wordings of one item stay in the same fold.

    The longest known item found as whole words; a note with none is a group of its own.
    """
    items = {
        clean(item) for table in (ITEMS, EXTRA) for values in table.values() for item in values
    }
    longest_first = sorted((i for i in items if i), key=lambda i: (-len(i), i))
    return [next((i for i in longest_first if f" {i} " in f" {t} "), t) for t in texts]


def bootstrap_difference(
    champion_ok: list[bool], candidate_ok: list[bool], rounds: int = 10_000, seed: int = 0
) -> tuple[float, float]:
    """95% interval of (candidate accuracy - champion accuracy), resampling the same notes.

    Paired: both models are judged on the same resampled notes. An interval that contains 0
    means the test set cannot tell the two apart.
    """
    deltas = [int(b) - int(a) for a, b in zip(champion_ok, candidate_ok, strict=True)]
    rng = random.Random(seed)
    n = len(deltas)
    means = sorted(sum(rng.choices(deltas, k=n)) / n for _ in range(rounds))
    return means[int(0.025 * rounds)], means[int(0.975 * rounds) - 1]
