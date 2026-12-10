"""
PySpark version of the Alfa feature step (one row of 157 features per application).

The numpy function `featurize_arrays` in `alfa_lgbm.py` is the reference. This file does the same
work with Spark DataFrames and checks that every feature matches the numpy version. It runs
Spark in local mode (one machine), not on a cluster. The measured times say how the two
implementations behave on one machine, not how Spark scales out.

    python spark_features.py make  --out /tmp/alfa_syn --apps 50000     # synthetic shards
    python spark_features.py check [--data DIR]                           # parity with numpy
    python spark_features.py bench --impl numpy|spark --data DIR          # time and peak RAM

Data layout (same as the dataset card of mllab/alfa_ct): one row per application, columns
`app_id`, `product`, `flag`, and `transactions`, a list of transactions, each a list of 20 numbers
in the order of FIELDS. The synthetic generator only exists to test and benchmark without
downloading 8 GB; its numbers are random and carry no credit signal.

Preconditions (checked by `validate_input`, which `check` runs first): every value is a finite
number and `app_id` is unique. Spark and numpy disagree on NaN (Spark sorts it above every number,
numpy compares it as False) and on repeated ids (Spark merges them into one group), so the claim
"same numbers" is only made for data that meets them.
"""

import argparse
import ast
import json
import os
import tempfile
import threading
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq


# ----------------------------------------------------------------------------------------------
# Reference: take the constants and `featurize_arrays` straight from alfa_lgbm.py, so there is a
# single source of truth (that file is a notebook script and cannot be imported without running
# the whole pipeline).
# ----------------------------------------------------------------------------------------------
def load_reference() -> dict:
    source = Path(__file__).with_name("alfa_lgbm.py").read_text(encoding="utf-8")
    wanted = {"FIELDS", "F", "SHARE_FIELDS", "NUNIQUE_FIELDS", "WINDOWS"}
    body = []
    for node in ast.parse(source).body:
        is_constant = isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id in wanted for t in node.targets
        )
        is_function = isinstance(node, ast.FunctionDef) and node.name == "featurize_arrays"
        if is_constant or is_function:
            body.append(node)
    namespace: dict = {"np": np}
    exec(compile(ast.Module(body=body, type_ignores=[]), "alfa_lgbm.py", "exec"), namespace)
    return namespace


REF = load_reference()
FIELDS: list[str] = REF["FIELDS"]
SHARE_FIELDS: dict[str, int] = REF["SHARE_FIELDS"]
NUNIQUE_FIELDS: list[str] = REF["NUNIQUE_FIELDS"]
WINDOWS: list[int] = REF["WINDOWS"]


def validate_input(data_dir: str) -> None:
    """Raise ValueError if the data break the preconditions of the parity claim.

    Reads each shard in small batches, so memory stays small even on a 160 MB shard."""
    ids = []
    for path in sorted(Path(data_dir).glob("*.parquet")):
        parquet = pq.ParquetFile(path)
        for batch in parquet.iter_batches(batch_size=1000, columns=["app_id", "transactions"]):
            flat = pc.list_flatten(pc.list_flatten(batch.column("transactions")))
            if flat.null_count:
                raise ValueError(f"{path.name}: null value in a transaction")
            if len(flat) and not pc.all(pc.is_finite(flat)).as_py():
                raise ValueError(f"{path.name}: NaN or infinite value in a transaction")
            ids.append(batch.column("app_id").to_numpy(zero_copy_only=False))
    all_ids = np.concatenate(ids) if ids else np.array([])
    if len(np.unique(all_ids)) != len(all_ids):
        raise ValueError("app_id is not unique across the shards")


def numpy_features(data_dir: str, out_dir: str | None = None) -> pd.DataFrame | None:
    """The existing implementation, applied shard by shard.

    Without `out_dir` the features of all shards are concatenated and returned (used by `check`).
    With `out_dir` each shard's features are written to a parquet file and then dropped, so the
    memory stays at one shard (used by `bench`, to compare memory fairly with Spark)."""
    frames = []
    for path in sorted(Path(data_dir).glob("*.parquet")):
        table = pq.read_table(path)
        seq = table.column("transactions").combine_chunks()
        counts = pc.list_value_length(seq).fill_null(0).to_numpy(zero_copy_only=False)
        values = pc.list_flatten(pc.list_flatten(seq)).to_numpy(zero_copy_only=False)
        values = values.astype(np.float64).reshape(-1, len(FIELDS))
        feats = pd.DataFrame(REF["featurize_arrays"](values, counts))
        feats = feats.drop(columns=["_inner_app_id_min", "_inner_app_id_max"])
        feats.insert(0, "app_id", table.column("app_id").to_numpy().astype(np.int64))
        if out_dir is not None:
            feats.to_parquet(Path(out_dir) / f"{path.stem}_features.parquet", index=False)
        else:
            frames.append(feats)
    return None if out_dir is not None else pd.concat(frames, ignore_index=True)


# ----------------------------------------------------------------------------------------------
# Spark implementation
# ----------------------------------------------------------------------------------------------
def make_session(memory: str = "4g", partitions: int = 16):
    from pyspark.sql import SparkSession

    return (
        SparkSession.builder.master("local[*]")
        .appName("alune-alfa-features")
        .config("spark.driver.memory", memory)
        .config("spark.sql.shuffle.partitions", str(partitions))
        .config("spark.sql.ansi.enabled", "false")  # x / 0 gives null, like numpy gives nan
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )


def spark_features(spark, data_dir: str):
    """DataFrame with the same columns as `numpy_features`."""
    from pyspark.sql import Column
    from pyspark.sql import functions as sf

    def as_flag(condition: Column) -> Column:
        return condition.cast("double")

    def div(num: Column, den: Column) -> Column:
        """num / den when den > 0, otherwise null (numpy: divide by where(den > 0, den, nan))."""
        return sf.when(den > 0, num / den)

    def distinct_count(x: Column) -> Column:
        """Number of distinct integer values. size(collect_set) avoids the Expand step that
        countDistinct adds (it copies every row once per distinct aggregate; 9 of them here)."""
        return sf.size(sf.collect_set(x.cast("long"))).cast("double")

    def non_negative(x: Column) -> Column:
        """max(x, 0) that keeps null (Spark's greatest() would skip the null and return 0)."""
        return sf.when(x.isNotNull(), sf.greatest(x, sf.lit(0.0)))

    apps = spark.read.parquet(data_dir)
    # "app" is the outer id (as in the numpy version); each transaction also repeats it inside
    tx = apps.select(sf.col("app_id").alias("app"), sf.explode("transactions").alias("t"))
    tx = tx.select("app", *[sf.col("t")[i].cast("double").alias(name) for i, name in enumerate(FIELDS)])

    amnt, db, hour, hd = tx["amnt"], tx["days_before"], tx["hour"], tx["hour_diff"]
    valid = hd >= 0
    hd0 = sf.when(valid, hd).otherwise(0.0)

    # Stage 1: one pass over the transactions, raw sums / counts / extremes per application.
    raw: dict[str, Column] = {
        "cnt": sf.count(sf.lit(1)).cast("double"),
        "s_amnt": sf.sum(amnt),
        "ss_amnt": sf.sum(amnt * amnt),
        "max_amnt": sf.max(amnt),
        "min_amnt": sf.min(amnt),
        "n_zero_amnt": sf.sum(as_flag(amnt == 0)),
        "min_db": sf.min(db),
        "max_db": sf.max(db),
        "nu_db": distinct_count(db),
        "s_hour": sf.sum(hour),
        "n_night": sf.sum(as_flag((hour >= 0) & (hour <= 5))),
        "n_valid": sf.sum(as_flag(valid)),
        "s_hd": sf.sum(hd0),
        "ss_hd": sf.sum(hd0 * hd0),
        "s_loghd": sf.sum(sf.log1p(hd0)),
        "max_hd": sf.max(sf.when(valid, hd).otherwise(-1.0)),
        "n_burst": sf.sum(as_flag(valid & (hd < 1))),
        "nu_week": distinct_count(tx["weekofyear"]),
        "max_txn": sf.max(tx["transaction_number"]),
    }
    for w in WINDOWS:
        inside = db <= w
        raw[f"n_{w}"] = sf.sum(as_flag(inside))
        raw[f"sa_{w}"] = sf.sum(amnt * as_flag(inside))
        raw[f"max_a_{w}"] = sf.max(sf.when(inside, amnt))
    for name in NUNIQUE_FIELDS:
        raw[f"nu_{name}"] = distinct_count(tx[name])
    for name, cap in SHARE_FIELDS.items():
        code = tx[name].cast("long")
        for k in range(cap):
            raw[f"c_{name}_{k}"] = sf.sum(as_flag(code == k))
        raw[f"c_{name}_other"] = sf.sum(as_flag(code >= cap))
    for k in range(SHARE_FIELDS["income_flag"]):
        raw[f"sa_flag_{k}"] = sf.sum(amnt * as_flag(tx["income_flag"].cast("long") == k))
    for k in range(SHARE_FIELDS["mcc_category"]):
        raw[f"sa_cat_{k}"] = sf.sum(amnt * as_flag(tx["mcc_category"].cast("long") == k))

    grouped = tx.groupBy("app").agg(*[expr.alias(name) for name, expr in raw.items()])

    # Applications with no transaction have no row after explode: join them back from the table.
    base = apps.select(sf.col("app_id").alias("app"))
    agg = base.join(grouped, on="app", how="left")
    counts = ["cnt", "nu_db", "nu_week", *[f"n_{w}" for w in WINDOWS], *[f"nu_{n}" for n in NUNIQUE_FIELDS]]
    agg = agg.fillna(0.0, subset=counts)  # numpy counts an empty group as 0, not as missing

    # Stage 2: derived features, same formulas as featurize_arrays.
    c = {name: agg[name] for name in agg.columns}
    cnt = c["cnt"]
    out: dict[str, Column] = {"app_id": c["app"], "n_tx": cnt, "log_n_tx": sf.log1p(cnt)}

    mean = div(c["s_amnt"], cnt)
    std = sf.sqrt(non_negative(div(c["ss_amnt"], cnt) - mean * mean))
    out["amnt_mean"], out["amnt_std"] = mean, std
    out["amnt_max"], out["amnt_min"] = c["max_amnt"], c["min_amnt"]
    out["amnt_cv"] = div(std, mean)
    out["amnt_missing_share"] = div(c["n_zero_amnt"], cnt)

    span = c["max_db"] - c["min_db"]
    out["db_min"], out["db_max"], out["db_span"] = c["min_db"], c["max_db"], span
    out["tx_per_day"] = cnt / (span + 1)
    out["active_days"] = c["nu_db"]
    out["active_day_ratio"] = c["nu_db"] / (span + 1)
    for w in WINDOWS:
        out[f"n_{w}"] = c[f"n_{w}"]
        out[f"share_{w}"] = div(c[f"n_{w}"], cnt)
    out["trend_30_vs_180"] = (c["n_30"] / 30) / (c["n_180"] / 180 + 1e-9)
    out["trend_90_vs_365"] = (c["n_90"] / 90) / (c["n_365"] / 365 + 1e-9)
    out["amnt_share_30"] = div(c["sa_30"], c["s_amnt"])

    out["hour_mean"] = div(c["s_hour"], cnt)
    out["night_share"] = div(c["n_night"], cnt)

    hd_mean = div(c["s_hd"], c["n_valid"])
    hd_std = sf.sqrt(non_negative(div(c["ss_hd"], c["n_valid"]) - hd_mean * hd_mean))
    out["hd_mean"] = hd_mean
    out["hd_cv"] = div(hd_std, hd_mean)
    out["hd_log_mean"] = div(c["s_loghd"], c["n_valid"])
    out["hd_max"] = c["max_hd"]
    out["burst_share"] = div(c["n_burst"], c["n_valid"])

    out["active_weeks"] = c["nu_week"]
    out["active_week_ratio"] = sf.when(span.isNotNull(), c["nu_week"] / sf.greatest((span + 1) / 7, sf.lit(1.0)))
    for name in NUNIQUE_FIELDS:
        out[f"nuniq_{name}"] = c[f"nu_{name}"]
    for name, cap in SHARE_FIELDS.items():
        for k in range(cap):
            out[f"share_{name}_{k}"] = div(c[f"c_{name}_{k}"], cnt)
        out[f"share_{name}_other"] = div(c[f"c_{name}_other"], cnt)
    for k in range(SHARE_FIELDS["income_flag"]):
        out[f"amnt_share_income_flag_{k}"] = div(c[f"sa_flag_{k}"], c["s_amnt"])
    for k in range(SHARE_FIELDS["mcc_category"]):
        out[f"amnt_share_mcc_category_{k}"] = div(c[f"sa_cat_{k}"], c["s_amnt"])
        out[f"amnt_mean_mcc_category_{k}"] = div(c[f"sa_cat_{k}"], c[f"c_mcc_category_{k}"])
    for w in WINDOWS:
        out[f"amnt_mean_{w}"] = div(c[f"sa_{w}"], c[f"n_{w}"])
        out[f"amnt_max_{w}"] = c[f"max_a_{w}"]
    out["amnt_mean_30_vs_all"] = div(out["amnt_mean_30"], mean)
    out["tx_number_max"] = c["max_txn"]

    return agg.select(*[expr.alias(name) for name, expr in out.items()])


# ----------------------------------------------------------------------------------------------
# Synthetic data
# ----------------------------------------------------------------------------------------------
def make_data(out_dir: str, n_apps: int, seed: int = 0, shard_apps: int = 10_000) -> None:
    rng = np.random.default_rng(seed)
    os.makedirs(out_dir, exist_ok=True)
    n_fields = len(FIELDS)
    geometric = lambda p, hi, size: np.minimum(rng.geometric(p, size) - 1, hi)  # noqa: E731

    for shard, start in enumerate(range(0, n_apps, shard_apps)):
        n = min(shard_apps, n_apps - start)
        counts = rng.lognormal(4.2, 0.8, n).astype(int) + 1
        counts[rng.random(n) < 0.01] = 0  # a few applications with no transaction
        total = int(counts.sum())
        idx = np.repeat(np.arange(n), counts)
        starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
        app_ids = np.arange(start, start + n, dtype=np.int64) + 1000

        col: dict[str, np.ndarray] = {
            "app_id": app_ids[idx].astype(float),
            "amnt": np.where(rng.random(total) < 0.02, 0.0, rng.lognormal(0, 1, total) * rng.lognormal(0, 0.5, n)[idx]),
            "currency": geometric(0.6, 8, total),
            "operation_kind": geometric(0.4, 11, total),
            "card_type": rng.integers(0, 6, total),
            "operation_type": rng.integers(0, 40, total),
            "operation_type_group": geometric(0.5, 9, total),
            "ecommerce_flag": rng.integers(0, 2, total),
            "payment_system": rng.integers(0, 10, total),
            "income_flag": rng.integers(0, 5, total),
            "mcc": rng.integers(0, 300, total),
            "country": geometric(0.7, 20, total),
            "city": geometric(0.05, 600, total),
            "mcc_category": rng.integers(0, 24, total),
            "day_of_week": rng.integers(0, 7, total),
            "hour": rng.integers(0, 24, total),
            "days_before": rng.integers(0, 400, total),
            "weekofyear": rng.integers(0, 53, total),
            "hour_diff": rng.integers(-1, 300, total),
            "transaction_number": np.arange(total) - starts[idx] + 1,
        }
        values = np.column_stack([col[name].astype(float) for name in FIELDS])
        inner = pa.ListArray.from_arrays(pa.array(np.arange(0, total * n_fields + 1, n_fields, dtype=np.int32)),
                                         pa.array(values.ravel()))  # fmt: skip
        outer = pa.ListArray.from_arrays(pa.array(np.concatenate([[0], np.cumsum(counts)]).astype(np.int32)), inner)
        table = pa.table({
            "app_id": pa.array(app_ids),
            "product": pa.array(rng.integers(0, 4, n).astype(np.int64)),
            "flag": pa.array((rng.random(n) < 0.03).astype(np.int64)),
            "transactions": outer,
        })  # fmt: skip
        pq.write_table(table, Path(out_dir) / f"train_{shard:03d}.parquet")
        print(f"shard {shard}: {n} applications, {total} transactions")


# ----------------------------------------------------------------------------------------------
# Parity check and benchmark
# ----------------------------------------------------------------------------------------------
def compare(reference: pd.DataFrame, candidate: pd.DataFrame, rtol: float = 1e-6, atol: float = 1e-6) -> dict:
    reference = reference.sort_values("app_id").reset_index(drop=True)
    candidate = candidate.sort_values("app_id").reset_index(drop=True)
    missing = set(reference.columns) ^ set(candidate.columns)
    if missing:
        return {"ok": False, "column_mismatch": sorted(missing)}
    if len(reference) != len(candidate) or not (reference["app_id"] == candidate["app_id"]).all():
        return {"ok": False, "rows": [len(reference), len(candidate)]}
    bad, worst = {}, 0.0
    for name in reference.columns:
        a = reference[name].to_numpy(dtype=float)
        b = candidate[name].to_numpy(dtype=float)
        if not np.allclose(a, b, rtol=rtol, atol=atol, equal_nan=True):
            diff = np.nanmax(np.abs(a - b)) if (~np.isnan(a) & ~np.isnan(b)).any() else float("nan")
            bad[name] = {"max_abs_diff": float(diff), "nan_mismatch": int((np.isnan(a) != np.isnan(b)).sum())}
        both = ~np.isnan(a) & ~np.isnan(b)
        if both.any():
            worst = max(worst, float(np.max(np.abs(a[both] - b[both]) / (np.abs(a[both]) + 1.0))))
    return {"ok": not bad, "rows": len(reference), "columns": len(reference.columns) - 1,
            "worst_relative_diff": worst, "different": bad}  # fmt: skip


class PeakMemory:
    """Samples the resident memory of this process and its children (the Spark JVM)."""

    def __init__(self, interval: float = 0.05):
        self.interval, self.peak, self._stop = interval, 0, threading.Event()

    def _run(self):
        import psutil

        me = psutil.Process()
        while not self._stop.is_set():
            try:
                rss = me.memory_info().rss + sum(p.memory_info().rss for p in me.children(recursive=True))
                self.peak = max(self.peak, rss)
            except psutil.Error:
                pass
            time.sleep(self.interval)

    def __enter__(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._thread.join()


def cmd_check(args) -> int:
    with tempfile.TemporaryDirectory(prefix="alfa_syn_") as tmp:
        data = args.data
        if data is None:
            data = tmp
            make_data(data, args.apps, seed=1, shard_apps=max(args.apps // 3, 1))
        validate_input(data)
        spark = make_session()
        try:
            expected = numpy_features(data)
            actual = spark_features(spark, data).toPandas()
        finally:
            spark.stop()
    result = compare(expected, actual)
    print(json.dumps(result, indent=2))
    print("PARITY OK" if result["ok"] else "PARITY FAILED")
    return 0 if result["ok"] else 1


def cmd_bench(args) -> int:
    with tempfile.TemporaryDirectory(prefix="alfa_out_") as out, PeakMemory() as memory:
        t0 = time.perf_counter()
        if args.impl == "numpy":
            numpy_features(args.data, out_dir=out)
            startup = 0.0
        else:
            spark = make_session(args.memory)
            try:
                startup = time.perf_counter() - t0
                spark_features(spark, args.data).write.mode("overwrite").parquet(str(Path(out) / "features"))
            finally:
                spark.stop()
        total = time.perf_counter() - t0
    summary = {"impl": args.impl, "data": args.data, "seconds_total": round(total, 2),
               "seconds_startup": round(startup, 2), "seconds_job": round(total - startup, 2),
               "peak_rss_mb": round(memory.peak / 1e6), "cpus": os.cpu_count()}  # fmt: skip
    print(json.dumps(summary))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    make = sub.add_parser("make", help="write synthetic shards")
    make.add_argument("--out", required=True)
    make.add_argument("--apps", type=int, default=50_000)
    make.add_argument("--seed", type=int, default=0)
    check = sub.add_parser("check", help="compare Spark with numpy")
    check.add_argument("--data")
    check.add_argument("--apps", type=int, default=3000)
    bench = sub.add_parser("bench", help="time one implementation")
    bench.add_argument("--impl", choices=["numpy", "spark"], required=True)
    bench.add_argument("--data", required=True)
    bench.add_argument("--memory", default="4g", help="Spark driver memory")
    args = parser.parse_args()
    if args.command == "make":
        make_data(args.out, args.apps, args.seed)
        return 0
    return cmd_check(args) if args.command == "check" else cmd_bench(args)


if __name__ == "__main__":
    raise SystemExit(main())
