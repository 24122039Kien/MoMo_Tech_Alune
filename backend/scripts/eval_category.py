"""
How good is the spending-category model, and against what?

    python scripts/eval_category.py [--report path.md]

Two test sets, neither used for training:
- data/category/eval.csv: 300 notes in a realistic mix of categories and writing styles, written
  by a separate generator that never saw the training data, labelled twice (`label` by the
  writer, `label_b` by an independent annotator who did not see `label`).
- tests/category_holdout.py: 136 notes written by hand by the author of the training phrases
  (less independent; kept as a second check).

Methods compared: always the most common category, the keyword rules of voice_records.py, the
model, and the model with the rules as fallback (what the app uses).
"""

import argparse
import csv
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sklearn.metrics import (  # noqa: E402
    cohen_kappa_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)

from alune.ml.category.model import _model as _loaded  # noqa: E402
from alune.ml.category.model import probabilities  # noqa: E402
from alune.ml.category.text import clean  # noqa: E402
from alune.voice_records import _EXPENSE  # noqa: E402
from tests.category_holdout import CASES  # noqa: E402

EVAL_CSV = ROOT / "data" / "category" / "eval.csv"
LABELS = [
    "food", "shopping", "transport", "entertainment", "bill_utility", "bill_phone", "tuition",
    "p2p_out", "other",
]  # fmt: skip
THRESHOLD = 0.5


def rules(note: str) -> str:
    return next((c for c, pattern in _EXPENSE if pattern.search(note.lower())), "other")


def model_raw(note: str) -> tuple[str, float]:
    scores = probabilities(note)
    if not scores:
        return "other", 0.0
    best = max(scores, key=scores.__getitem__)
    return best, scores[best]


def model(note: str) -> str:
    return model_raw(note)[0]


def model_or_rules(note: str) -> str:
    """The model when it is sure, the rules otherwise (an alternative the app does not use)."""
    label, confidence = model_raw(note)
    return label if confidence >= THRESHOLD else rules(note)


app = model  # the app shows the model's guess, asking the user to check it when unsure


def read_eval() -> list[dict]:
    with EVAL_CSV.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def accuracy(y: list[str], p: list[str]) -> float:
    return sum(a == b for a, b in zip(y, p, strict=True)) / len(y)


def bootstrap(y: list[str], p: list[str], n: int = 2000, seed: int = 0) -> tuple[float, float]:
    """95% interval of the accuracy by resampling the notes."""
    rng = random.Random(seed)
    pairs = list(zip(y, p, strict=True))
    scores = sorted(
        sum(a == b for a, b in rng.choices(pairs, k=len(pairs))) / len(pairs) for _ in range(n)
    )
    return scores[int(0.025 * n)], scores[int(0.975 * n)]


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def section_methods(title: str, notes: list[str], y: list[str], out: list[str]) -> None:
    majority = Counter(y).most_common(1)[0][0]
    methods = {
        f"always '{majority}'": lambda _: majority,
        "keyword rules": rules,
        "model": model,
        "model (app)": model,
        "model, rules if unsure": model_or_rules,
    }
    out += [f"\n## {title} ({len(y)} notes)\n", "| Method | Accuracy (95% CI) | Macro-F1 |"]
    out += ["|---|---|---|"]
    for name, method in methods.items():
        p = [method(n) for n in notes]
        low, high = bootstrap(y, p)
        f1 = f1_score(y, p, labels=LABELS, average="macro", zero_division=0)
        out.append(f"| {name} | {pct(accuracy(y, p))} ({pct(low)}–{pct(high)}) | {f1:.3f} |")


def section_details(notes: list[str], y: list[str], out: list[str]) -> None:
    p = [app(n) for n in notes]
    prec, rec, f1, support = precision_recall_fscore_support(y, p, labels=LABELS, zero_division=0)
    out += ["\n### Per category (app)\n", "| Category | Precision | Recall | F1 | Notes |"]
    out += ["|---|---|---|---|---|"]
    for i, label in enumerate(LABELS):
        out.append(f"| {label} | {prec[i]:.2f} | {rec[i]:.2f} | {f1[i]:.2f} | {support[i]} |")
    matrix = confusion_matrix(y, p, labels=LABELS)
    out += ["\n### Confusion matrix (rows: true, columns: predicted)\n"]
    out += ["| | " + " | ".join(label[:6] for label in LABELS) + " |"]
    out += ["|---" * (len(LABELS) + 1) + "|"]
    for label, row in zip(LABELS, matrix, strict=True):
        out.append(f"| {label} | " + " | ".join(str(v) for v in row) + " |")


def section_threshold(notes: list[str], y: list[str], out: list[str]) -> None:
    raw = [model_raw(n) for n in notes]
    out += ["\n### Model alone: answered vs. right when it answers\n"]
    out += ["| Min. confidence | Answers | Right when it answers |", "|---|---|---|"]
    for t in (0.0, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
        kept = [(label, truth) for (label, c), truth in zip(raw, y, strict=True) if c >= t]
        right = sum(a == b for a, b in kept) / len(kept) if kept else 0.0
        out.append(f"| {t:.1f} | {pct(len(kept) / len(y))} | {pct(right)} |")


def section_groups(rows: list[dict], out: list[str]) -> None:
    out += ["\n### By writing style and difficulty (app vs. rules)\n"]
    out += ["| Group | Notes | App | Rules |", "|---|---|---|---|"]
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(f"style: {row['style']}", []).append(row)
        key = "ambiguous" if row["ambiguous"] == "1" else "clear"
        groups.setdefault(f"labeller says: {key}", []).append(row)
    for name, group in sorted(groups.items()):
        y = [r["label"] for r in group]
        notes = [r["note"] for r in group]
        app_acc = accuracy(y, [app(n) for n in notes])
        rules_acc = accuracy(y, [rules(n) for n in notes])
        out.append(f"| {name} | {len(group)} | {pct(app_acc)} | {pct(rules_acc)} |")


def section_agreement(rows: list[dict], out: list[str]) -> list[dict]:
    """Two labellers: how often they agree, and the notes both agree on."""
    if not rows or not rows[0].get("label_b"):
        out.append("\nNo second labeller yet (`label_b` empty).")
        return rows
    a, b = [r["label"] for r in rows], [r["label_b"] for r in rows]
    agreed = [r for r in rows if r["label"] == r["label_b"]]
    out += ["\n## Agreement between the two labellers\n"]
    out.append(
        f"Same label on {len(agreed)}/{len(rows)} notes ({pct(len(agreed) / len(rows))}), "
        f"Cohen's kappa {cohen_kappa_score(a, b):.3f}."
    )
    out.append("\nNotes the labellers disagree on:\n")
    for r in rows:
        if r["label"] != r["label_b"]:
            out.append(f"- `{r['note']}`: {r['label']} / {r['label_b']} (app: {app(r['note'])})")
    return agreed


def section_novelty(rows: list[dict], out: list[str]) -> None:
    """Accuracy by how close each note is to its nearest training text (cosine, TF-IDF).

    Training and test notes come from similar generators; a note almost identical to a
    training text says little about notes the model has really never seen.
    """
    from scripts.train_category import training_set

    pipeline = _loaded()
    if pipeline is None:
        return
    vectorizer = pipeline.named_steps["tfidf"]
    train = vectorizer.transform(training_set()[0])
    notes = [clean(r["note"]) for r in rows]
    nearest = (vectorizer.transform(notes) @ train.T).max(axis=1).toarray().ravel()
    out += ["\n### By closeness to the nearest training text\n"]
    out += ["| Nearest cosine | Notes | App | Rules |", "|---|---|---|---|"]
    for low, high in ((0.0, 0.6), (0.6, 0.8), (0.8, 0.95), (0.95, 1.01)):
        group = [r for r, s in zip(rows, nearest, strict=True) if low <= s < high]
        if group:
            y = [r["label"] for r in group]
            app_acc = pct(accuracy(y, [app(r["note"]) for r in group]))
            rules_acc = pct(accuracy(y, [rules(r["note"]) for r in group]))
            band = f"{low:.2f}–{min(high, 1):.2f}"
            out.append(f"| {band} | {len(group)} | {app_acc} | {rules_acc} |")


def section_mistakes(rows: list[dict], out: list[str]) -> None:
    wrong = [(r["note"], r["label"], app(r["note"])) for r in rows if app(r["note"]) != r["label"]]
    out += [f"\n### Every mistake of the app on notes both labellers agree on ({len(wrong)})\n"]
    out += [f"- `{note}`: {truth} -> {got}" for note, truth, got in wrong]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()

    out = ["# Spending-category model: evaluation", ""]
    rows = read_eval()
    agreed = section_agreement(rows, out)
    for title, subset in (("Independent set, all notes", rows), ("Labellers agree", agreed)):
        notes, y = [r["note"] for r in subset], [r["label"] for r in subset]
        section_methods(title, notes, y, out)
    notes, y = [r["note"] for r in agreed], [r["label"] for r in agreed]
    section_details(notes, y, out)
    section_threshold(notes, y, out)
    section_groups(agreed, out)
    section_novelty(agreed, out)
    section_mistakes(agreed, out)
    section_methods(
        "Author's hand-written set", [n for n, _ in CASES], [lab for _, lab in CASES], out
    )
    text = "\n".join(out) + "\n"
    if args.report:
        args.report.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
