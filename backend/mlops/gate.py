"""
Quality gate: may a new model replace the one the app ships?

    python -m mlops.gate                      # a retrain of the shipped config
    python -m mlops.gate --config words       # any config of mlops/common.py

Exit code 1, so CI can block the change, when on eval.csv
- the candidate is worse than the committed artifact by more than TOLERANCE, or
- the committed artifact is worse than the score recorded when it was trained: the code around
  it changed (clean(), a library). A retrained candidate learns the damaged text and hides this.
Needs scikit-learn only, not MLflow.
"""

import argparse
import json
import sys

import joblib

from alune.ml.category.model import ARTIFACTS, CONFIG_FILE, MODEL_FILE
from mlops.common import CONFIGS, bootstrap_difference, build, eval_set, training_set

TOLERANCE = 0.01  # 3 of 300 notes: smaller differences are noise


def passes(candidate: float, champion: float, tolerance: float = TOLERANCE) -> bool:
    return candidate >= champion - tolerance - 1e-9


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="baseline", choices=sorted(CONFIGS))
    args = parser.parse_args()

    texts, labels, _ = training_set()
    test_texts, test_labels = eval_set()
    shipped = joblib.load(ARTIFACTS / MODEL_FILE)
    new = build(**CONFIGS[args.config]).fit(texts, labels)
    champion_ok = list(shipped.predict(test_texts) == test_labels)
    candidate_ok = list(new.predict(test_texts) == test_labels)
    champion = sum(champion_ok) / len(champion_ok)
    candidate = sum(candidate_ok) / len(candidate_ok)
    low, high = bootstrap_difference(champion_ok, candidate_ok)
    recorded = json.loads((ARTIFACTS / CONFIG_FILE).read_text(encoding="utf-8"))["eval_accuracy"]
    held = passes(champion, recorded)
    ok = held and passes(candidate, champion)
    print(
        f"champion {champion:.3f} | candidate {args.config} {candidate:.3f} | "
        f"{'PASS' if ok else 'FAIL'}"
    )
    print(f"difference 95% interval [{low:+.3f}, {high:+.3f}]")
    if not held:
        print(f"the shipped model scored {recorded:.3f} when it was trained: what changed since?")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
