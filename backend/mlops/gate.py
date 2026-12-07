"""
Quality gate: may a new model replace the one the app ships?

    python -m mlops.gate                      # a retrain of the shipped config
    python -m mlops.gate --config words       # any config of mlops/common.py

Exit code 1 when the candidate is worse than the committed artifact by more than TOLERANCE on
eval.csv, so CI can block the change. Needs scikit-learn only, not MLflow.
"""

import argparse
import sys

import joblib

from alune.ml.category.model import ARTIFACTS, MODEL_FILE
from mlops.common import CONFIGS, build, eval_set, training_set

TOLERANCE = 0.01  # 3 of 300 notes: smaller differences are noise


def passes(candidate: float, champion: float, tolerance: float = TOLERANCE) -> bool:
    return candidate >= champion - tolerance - 1e-9


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="baseline", choices=sorted(CONFIGS))
    args = parser.parse_args()

    texts, labels, _ = training_set()
    test_texts, test_labels = eval_set()
    champion = joblib.load(ARTIFACTS / MODEL_FILE).score(test_texts, test_labels)
    candidate = build(**CONFIGS[args.config]).fit(texts, labels).score(test_texts, test_labels)
    ok = passes(candidate, champion)
    print(
        f"champion {champion:.3f} | candidate {args.config} {candidate:.3f} | "
        f"{'PASS' if ok else 'FAIL'}"
    )
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
