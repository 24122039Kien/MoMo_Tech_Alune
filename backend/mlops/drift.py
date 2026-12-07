"""
Drift check with PSI (Population Stability Index) on what the model outputs.

    python -m mlops.drift

PSI = sum over bins of (new - ref) * ln(new / ref), on two distributions of shares.
Usual reading: < 0.1 stable, 0.1-0.25 watch, > 0.25 changed. It needs no true labels, which is
why it can run in production; it says the traffic changed, not that the model got worse.

The app has no real traffic, so the "new" batches here are SIMULATED.
"""

import argparse
import json
import math
import random
from pathlib import Path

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


def confidence_bin(confidence: float | None) -> str:
    return "none" if confidence is None else str(min(int(confidence * 5), 4))


def from_log(path: Path) -> tuple[list[str], list[str]]:
    """The same two lists as outputs(), read from the predictions the app logged."""
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    return [r["label"] for r in rows], [confidence_bin(r["confidence"]) for r in rows]


def outputs(notes: list[str]) -> tuple[list[str], list[str]]:
    """Predicted category and a confidence bin for every note."""
    guesses = [classify(note) for note in notes]
    labels = [g.category if g else "none" for g in guesses]
    confidence = [confidence_bin(g.confidence if g else None) for g in guesses]
    return labels, confidence


def verdict(value: float) -> str:
    return "stable" if value < 0.1 else "watch" if value < 0.25 else "CHANGED"


def report(name: str, reference: tuple, new: tuple) -> None:
    a, b = psi(reference[0], new[0]), psi(reference[1], new[1])
    print(f"{name:22} category PSI {a:5.2f} {verdict(a):8} | confidence PSI {b:5.2f} {verdict(b)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", type=Path, help="prediction log of the app instead of simulation")
    args = parser.parse_args()
    notes, _ = eval_set()
    if args.log:
        logged = from_log(args.log)
        print(f"{len(logged[0])} logged predictions (under ~200, PSI is mostly noise)")
        if logged[0]:
            report(args.log.name, outputs(notes), logged)
        return
    random.Random(0).shuffle(notes)
    reference, same = notes[:150], notes[150:]
    batches = {
        "same kind of notes": same,
        "mostly one topic": [n for n in same if classify(n).category == "food"] * 5 + same[:20],
        "unknown words": [f"zxq {i} wvu kjh" for i in range(150)],
    }
    expected = outputs(reference)
    for name, batch in batches.items():
        report(name, expected, outputs(batch))


if __name__ == "__main__":
    main()
