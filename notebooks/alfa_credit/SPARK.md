# Alfa features in PySpark

[`spark_features.py`](spark_features.py) rebuilds the per-application feature table of `alfa_lgbm.py` with Spark DataFrames, and checks that it gives the same numbers as the numpy version. It runs Spark in **local mode on one machine**, not on a cluster.

## Why

The feature step is a group-by over transactions: sums, means, extremes, distinct counts and shares per application. The numpy version loads a shard into memory and uses `bincount` / `reduceat`. That works while a shard fits in RAM. The same step in Spark is a `groupBy("app").agg(...)` that does not need the data in memory at once and moves to a cluster without a rewrite.

## What it does

1. Reads the parquet shards (`app_id`, `product`, `flag`, `transactions` = list of 20-number lists).
2. `explode` the transactions into one row per transaction, name the 20 fields.
3. **Stage 1**: one `groupBy` pass with about 130 raw aggregates (sums, counts, min/max, distinct counts).
4. Applications with no transaction are joined back, because `explode` drops them. Their counts become 0 and their means stay missing, as in numpy.
5. **Stage 2**: derive the 157 features from the raw aggregates with the same formulas as `featurize_arrays`.

The constants (`FIELDS`, `SHARE_FIELDS`, `WINDOWS`, ...) and the numpy reference are read from `alfa_lgbm.py` itself (`ast`), so there is one definition of the features, not two copies.

## Spark details worth knowing

- **Division by zero.** numpy gives `nan`; Spark with ANSI mode on raises an error. The code turns ANSI off and also guards each division (`when(den > 0, num / den)`), so a missing value is null in both.
- **`greatest(x, 0)` skips nulls.** `max(x, 0)` in numpy keeps `nan`; Spark's `greatest` would return 0 for a null input. A small helper keeps the null, which matters for applications with no transaction.
- **`countDistinct` is expensive here.** Spark rewrites several distinct aggregates with an `Expand` step that copies every row once per distinct column (9 of them, plus one copy for the ordinary aggregates). Replacing them with `size(collect_set(x))` made the job about 5 times faster (see below) and the results stay identical.

## Check (parity with numpy)

```
python spark_features.py check               # builds 3,000 synthetic applications and compares
python spark_features.py check --data DIR    # compares on real shards
```

**On real data** (the first two shards of `mllab/alfa_ct`, 45,643 applications): all **157 features match**, worst relative difference 1.5e-15, missing values in the same places.

On synthetic data (3,000 applications, about 1% with no transaction): all **157 features match**, the worst relative difference is about 5e-16 (floating-point order of summation), and missing values are missing in the same rows. The comparer itself is tested: a 0.1% change or a `nan` against `0` is reported as a difference.

## Benchmark

```
python spark_features.py make --out /tmp/alfa_bench --apps 50000     # 217 MB, 4.6 M transactions
python spark_features.py bench --impl numpy --data /tmp/alfa_bench
python spark_features.py bench --impl spark --data /tmp/alfa_bench
```

Machine: WSL, 12 logical CPUs, 7.5 GB RAM, PySpark 4.3.0 on Java 25, driver memory 4 GB, `local[*]`. Each run reads the shards and writes a parquet file of features. Peak memory is the sum of resident memory of the Python process and the Spark JVM, sampled every 50 ms.

| Implementation | Total time | Of which Spark start-up | Peak memory |
|---|---|---|---|
| numpy (shard by shard, first version: results kept in memory) | 13.7, 21.4, 21.0 s | 0 | about 1.35 GB |
| Spark, `countDistinct` | 97.8, 130.9, 108.4 s | 4.5 to 7.8 s | about 5.2 GB |
| Spark, `size(collect_set)` | 21.2, 23.8, 22.5 s | 4.5 to 5.6 s | 4.8 to 5.2 GB |

How to read it:

- On one machine with data that fits in memory, **Spark is not faster than numpy** (about the same after the fix). The JVM, the shuffle and the driver heap cost more than they save here.
- Spark pays off when the data no longer fits on one machine, or when the step must run on a cluster next to the rest of a data platform. This test does not show that, because it never left one machine.
- The synthetic data are random values with the real column layout, so they say nothing about the credit signal. The real-shard run below uses actual data, but the features are only compared, not used to train.
- The 4 GB driver heap is a setting, not a measured need; the peak memory would be lower with a smaller heap and more spilling.

### On the two real shards (330 MB, 45,643 applications)

Same machine and settings, 3 runs each, both implementations read the same shards and write the feature table.

| Implementation | Total time | Spark start-up | Peak memory |
|---|---|---|---|
| numpy (each shard written out, then dropped) | 37.8, 27.9, 26.1 s | 0 | 4.8 to 5.0 GB |
| Spark, `size(collect_set)` | 39.5, 33.9, 34.0 s | 5.0 to 7.5 s | 5.3 GB (one run showed 10.4 GB, see below) |

- Spark is about 20% slower than numpy here (median 34 s against 28 s). The first numpy run (37.8 s) was slower, probably a cold disk cache; the spread between runs is large, so do not read more into the gap than "similar, numpy slightly ahead".
- The memory is about equal: each real shard holds about 22,700 applications, so numpy loads a much bigger piece at once than in the synthetic test (10,000 applications per shard). The "4 times the memory" in the synthetic table comes from that smaller shard, not from a property of numpy. Memory depends on the shard size you choose.
- One Spark run reported 10.4 GB. The sampler adds up the resident memory of the Python process and the JVM, and I did not investigate that run, so I do not know whether it is a real spike or double counting of shared pages. Treat the memory column as approximate.
- Conclusion unchanged: for data that fits in one machine, numpy is as good or better; Spark is justified by scale and by the platform it runs in, which this test does not cover.

## Requirements

`pyspark`, `numpy`, `pandas` (below 3, PySpark 4.3 warns about 3.x), `pyarrow`, `psutil`, and a Java runtime. The runs above used Python 3.14, PySpark 4.3.0 and OpenJDK 25; Spark documents Java 17 and 21 as the supported versions, so use one of those if Java 25 gives trouble.
