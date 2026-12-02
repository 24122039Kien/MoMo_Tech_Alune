"""alune/ml/features/portable.py against the notebook that defines the same 16 features.

The notebook downloads its data when imported, so only the function and the constants it
needs are cut out of its source and run, on random wallets.
"""

import ast
import math
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from alune.ml.features.portable import FEATURES, portable_features
from alune.schemas import Transaction

np = pytest.importorskip("numpy")

NOTEBOOK = Path(__file__).resolve().parents[2] / "notebooks" / "alfa_credit" / "alfa_lgbm.py"
NEEDED = {
    "FIELDS",
    "F",
    "SHARE_FIELDS",
    "NUNIQUE_FIELDS",
    "WINDOWS",
    "PORTABLE",
    "featurize_arrays",
}
VN = timezone(timedelta(hours=7))
SCORED_ON = date(2026, 11, 30)


def _notebook() -> dict:
    tree = ast.parse(NOTEBOOK.read_text(encoding="utf-8"))
    body = [
        node
        for node in tree.body
        if (isinstance(node, ast.FunctionDef) and node.name in NEEDED)
        or (
            isinstance(node, ast.Assign)
            and any(getattr(t, "id", None) in NEEDED for t in node.targets)
        )
    ]
    namespace = {"np": np}
    exec(compile(ast.Module(body=body, type_ignores=[]), str(NOTEBOOK), "exec"), namespace)
    assert set(namespace) >= NEEDED, f"not found in the notebook: {NEEDED - set(namespace)}"
    return namespace


def _wallet(rng: random.Random) -> list[Transaction]:
    # up to a full year, so that one ISO week number can appear in two years
    span = rng.choice([1, 20, 90, 200, 365])
    end = datetime(2026, 11, 30, tzinfo=VN)
    times = sorted(
        end
        - timedelta(days=rng.randint(0, span))
        + timedelta(hours=rng.randint(0, 23), minutes=rng.randint(0, 59))
        for _ in range(rng.randint(2, 120))
    )
    return [
        Transaction(
            tx_id=f"t{i}",
            ts=ts,
            amount=rng.choice([-1, 1]) * rng.randint(1, 500) * 1000,
            category="food",
            counterparty="x",
            counterparty_type="merchant",
        )
        for i, ts in enumerate(times)
    ]


def _notebook_features(nb: dict, txs: list[Transaction]) -> dict[str, float]:
    column = nb["F"]
    rows = np.zeros((len(txs), len(nb["FIELDS"])))
    for i, t in enumerate(txs):
        rows[i, column["amnt"]] = abs(t.amount)
        rows[i, column["hour"]] = t.ts.hour
        rows[i, column["days_before"]] = (SCORED_ON - t.ts.date()).days
        rows[i, column["weekofyear"]] = t.ts.isocalendar()[1]
        # Alfa marks the first transaction, which has no previous one, with a negative gap
        gap = (t.ts - txs[i - 1].ts).total_seconds() / 3600 if i else -1
        rows[i, column["hour_diff"]] = gap
        rows[i, column["transaction_number"]] = i + 1
    out = nb["featurize_arrays"](rows, np.array([len(txs)]))
    return {name: float(out[name][0]) for name in FEATURES}


def test_the_16_portable_features_equal_the_notebook() -> None:
    nb = _notebook()
    assert nb["PORTABLE"] == FEATURES
    rng = random.Random(0)
    different: dict[str, int] = {}
    for _ in range(500):
        txs = _wallet(rng)
        ours = portable_features(txs, SCORED_ON).values
        theirs = _notebook_features(nb, txs)
        for name in FEATURES:
            a, b = ours[name], theirs[name]
            both_missing = math.isnan(a) and math.isnan(b)
            if not both_missing and not math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9):
                different[name] = different.get(name, 0) + 1
    assert not different, f"wallets where a feature differs from the notebook: {different}"
