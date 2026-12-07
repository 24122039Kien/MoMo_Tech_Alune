"""
Drift check with PSI (Population Stability Index) on what the model outputs.

    python -m mlops.drift

PSI = sum over bins of (new - ref) * ln(new / ref), on two distributions of shares.
Usual reading: < 0.1 stable, 0.1-0.25 watch, > 0.25 changed. It needs no true labels, which is
why it can run in production; it says the traffic changed, not that the model got worse.

The app has no real traffic, so the "new" batches here are SIMULATED.
"""

import math
import random

from alune.ml.category.model import classify
from mlops.common import eval_set

EPS = 1e-4  # an empty bin would make the logarithm infinite


def psi(reference: list[str], new: list[str]) -> float:
    total = 0.0
    for bin_ in set(reference) | set(new):
        r = max(reference.count(bin_) / len(reference), EPS)
        n = max(new.count(bin_) / len(new), EPS)
        total += (n - r) * math.log(n / r)
    return total


def outputs(notes: list[str]) -> tuple[list[str], list[str]]:
    """Predicted category and a confidence bin for every note."""
    guesses = [classify(note) for note in notes]
    labels = [g.category if g else "none" for g in guesses]
    confidence = [f"{min(int(g.confidence * 5), 4)}" if g else "none" for g in guesses]
    return labels, confidence


def verdict(value: float) -> str:
    return "stable" if value < 0.1 else "watch" if value < 0.25 else "CHANGED"


def main() -> None:
    notes, _ = eval_set()
    random.Random(0).shuffle(notes)
    reference, same = notes[:150], notes[150:]
    batches = {
        "same kind of notes": same,
        "mostly one topic": [n for n in same if classify(n).category == "food"] * 5 + same[:20],
        "unknown words": [f"zxq {i} wvu kjh" for i in range(150)],
    }
    ref_labels, ref_conf = outputs(reference)
    for name, batch in batches.items():
        labels, conf = outputs(batch)
        a, b = psi(ref_labels, labels), psi(ref_conf, conf)
        print(
            f"{name:22} category PSI {a:5.2f} {verdict(a):8} | confidence PSI {b:5.2f} {verdict(b)}"
        )


if __name__ == "__main__":
    main()
