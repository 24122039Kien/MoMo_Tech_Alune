"""The data and the candidate models every MLOps script uses."""

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from alune.ml.category.text import clean
from scripts.train_category import EVAL_CSV, SEED, read, training_set

__all__ = ["CONFIGS", "build", "eval_set", "training_set"]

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
