"""Tests for spark_features.py. Skipped when pyspark or a Java runtime is missing.

Run:  python -m pytest notebooks/alfa_credit/test_spark_features.py -q
(CI does not run this file: the backend job has neither pyspark nor Java.)
"""

import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

pytest.importorskip("pyspark")
if shutil.which("java") is None:
    pytest.skip("no Java runtime", allow_module_level=True)

sys.path.insert(0, str(Path(__file__).parent))
import spark_features as sf  # noqa: E402


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    path = tmp_path_factory.mktemp("alfa")
    sf.make_data(str(path), 300, seed=3, shard_apps=100)
    return str(path)


@pytest.fixture(scope="module")
def spark():
    session = sf.make_session(memory="1g", partitions=4)
    yield session
    session.stop()


def test_spark_matches_numpy_on_every_feature(data, spark):
    sf.validate_input(data)
    result = sf.compare(sf.numpy_features(data), sf.spark_features(spark, data).toPandas())
    assert result["ok"], result
    assert result["columns"] == 157


def test_numpy_written_per_shard_equals_numpy_in_memory(data, tmp_path):
    assert sf.numpy_features(data, out_dir=str(tmp_path)) is None
    written = pd.concat([pd.read_parquet(f) for f in sorted(tmp_path.glob("*.parquet"))], ignore_index=True)
    assert sf.compare(sf.numpy_features(data), written)["ok"]


def test_compare_reports_a_difference_and_a_nan_against_zero():
    base = pd.DataFrame({"app_id": [1, 2], "x": [1.0, np.nan]})
    assert sf.compare(base, base.copy())["ok"]
    changed = base.copy()
    changed.loc[0, "x"] = 1.001
    assert not sf.compare(base, changed)["ok"]
    zero = base.copy()
    zero.loc[1, "x"] = 0.0
    assert not sf.compare(base, zero)["ok"]


def _write(path: Path, app_ids, values):
    """One shard: each app has one transaction of 20 numbers, all equal to `values`."""
    row = [float(values)] * len(sf.FIELDS)
    n = len(app_ids)
    nested = pa.list_(pa.list_(pa.float64()))
    table = pa.table(
        {
            "app_id": pa.array(app_ids, pa.int64()),
            "product": pa.array([0] * n),
            "flag": pa.array([0] * n),
            "transactions": pa.array([[row] for _ in app_ids], nested),
        }
    )
    pq.write_table(table, path)


def test_validate_input_rejects_nan(tmp_path):
    _write(tmp_path / "a.parquet", [1, 2], float("nan"))
    with pytest.raises(ValueError, match="NaN"):
        sf.validate_input(str(tmp_path))


def test_validate_input_rejects_duplicate_app_ids(tmp_path):
    _write(tmp_path / "a.parquet", [1, 2], 1.0)
    _write(tmp_path / "b.parquet", [2, 3], 1.0)
    with pytest.raises(ValueError, match="unique"):
        sf.validate_input(str(tmp_path))
