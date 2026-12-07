"""
How long does one classification take, inside the process (no HTTP, no network)?

    python -m mlops.latency
"""

import time

from alune.ml.category.model import classify
from mlops.common import eval_set


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[round(q * (len(ordered) - 1))]


def main(rounds: int = 5) -> None:
    notes, _ = eval_set()
    start = time.perf_counter()
    classify(notes[0])  # the first call loads the model: reported apart
    cold = (time.perf_counter() - start) * 1000
    times = []
    for note in notes * rounds:
        start = time.perf_counter()
        classify(note)
        times.append((time.perf_counter() - start) * 1000)
    print(
        f"cold start {cold:.0f} ms | {len(times)} calls | "
        + " | ".join(f"p{int(q * 100)} {percentile(times, q):.2f} ms" for q in (0.5, 0.95, 0.99))
    )


if __name__ == "__main__":
    main()
