# %% [markdown]
# # Alune: spend forecast model on Alfa Card Transactions
#
# **Question:** how much will this user spend in the next N days (N = 3, 7, 14, 30)? Not one
# number but a range: the 15th, 50th and 85th percentile ("7 in 10" between low and high),
# the way the app's insights page shows the end of the month.
#
# **Data:** [mllab/alfa_ct](https://huggingface.co/datasets/mllab/alfa_ct) (CC BY 4.0),
# card histories of Alfa-Bank clients. Amounts are normalized, categories are ID codes,
# time is `days_before` (days before the loan application). We only use spending over time.
#
# **Why it transfers to Vietnamese students:** every feature and the target are divided by
# the user's own mean daily spend. The model never sees a rouble or a dong, only "how this
# user's last weeks compare with their usual". The feature code is copied word for word
# from `backend/alune/insights/forecast_features.py` (a backend test checks the copy).
#
# **Steps:** download shards → sample users → several cut days per user → features and
# target → user-level split train/valid/test → 3 LightGBM quantile models → compare with
# naive baselines (median of past windows, recent pace, bootstrap of weeks = today's app
# method) → export artifacts + `spend_forecast.json`.
#
# **Before running:** Settings → Internet **On**, Accelerator **None** (CPU). Run once with
# `SMOKE = True` (2 shards, ~5 min), read the "Data checks" cell, then `SMOKE = False` and
# **Save & Run All**. Output: `/kaggle/working/alune_forecast_output.zip`.

# %%
# ===== Configuration =====
SMOKE = True  # True: 2 shards; False: N_SHARDS_FULL shards
N_SHARDS_FULL = 50
N_SHARDS = 2 if SMOKE else N_SHARDS_FULL
USERS_PER_SHARD = 1500 if SMOKE else 4000  # random sample per shard (Kaggle RAM ~30 GB)
CUTS_PER_USER = 3  # random cut days per user
HORIZONS = (3, 7, 14, 30)  # days ahead; the app asks for 1..30 (rest of the month)
MIN_TX = 30  # users with fewer transactions are skipped
SEED = 42
DL_WORKERS = 6
FEAT_WORKERS = 4
# income_flag codes are not documented: None = detect (most frequent code = spending,
# second = income) and print the table in "Data checks". Set by hand if the table says so.
SPEND_CODE = None
INCOME_CODE = None
BOOT_DRAWS = 200  # bootstrap-of-weeks baseline draws per sample
QUANTILES = {"q15": 0.15, "q50": 0.5, "q85": 0.85}

REPO = "mllab/alfa_ct"
RAW_DIR = "/tmp/alfa_raw"
OUT = "/kaggle/working/output"

# %%
import hashlib
import json
import os
import platform
import random
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

os.makedirs(OUT, exist_ok=True)
os.makedirs(RAW_DIR, exist_ok=True)
T0 = time.time()
LOG = open(f"{OUT}/run_log.txt", "a", encoding="utf-8")


def log(*parts):
    line = f"[{time.time() - T0:7.1f}s] " + " ".join(str(p) for p in parts)
    print(line, flush=True)
    LOG.write(line + "\n")
    LOG.flush()


ENV = {"python": sys.version.split()[0], "platform": platform.platform(), "cpus": os.cpu_count()}
for name in ["numpy", "pandas", "pyarrow", "lightgbm", "huggingface_hub"]:
    try:
        ENV[name] = __import__(name).__version__
    except Exception:
        ENV[name] = "MISSING"
log("environment", json.dumps(ENV))
if ENV["huggingface_hub"] == "MISSING":
    os.system(f"{sys.executable} -m pip install -q huggingface_hub")

# %% [markdown]
# ## Shared feature code (copied from the backend, do not edit here)

# %%
# --- shared features: begin ---
HISTORY_DAYS = 91
MIN_DAYS = 28
FEATURES = [
    "horizon",
    "history_share",
    "rate_7",
    "rate_14",
    "rate_28",
    "trend_28",
    "active_28",
    "max_day_28",
    "median_day",
    "week_cv",
    "cycle_ahead",
    "since_income",
    "income_ahead",
    "top_category_28",
]


def spend_features(daily, horizon, income_days_ago=(), category_totals_28=()):
    """Features of one user on one cut day, and the scale they are divided by.

    daily: spending of each day, oldest first; the last one is the cut day (91 kept).
    horizon: days ahead to forecast. income_days_ago: days from each income to the cut day
    (0 = that day). category_totals_28: spending of each category over the last 28 days.
    The model's target is spend over the horizon / (scale * horizon). None when there are
    fewer than 28 days or nothing was spent."""
    daily = [float(v) for v in daily][-HISTORY_DAYS:]
    n = len(daily)
    if n < MIN_DAYS or horizon < 1:
        return None
    scale = sum(daily) / n
    if scale <= 0:
        return None

    def rate(days):
        part = daily[-days:]
        return sum(part) / len(part) / scale

    last_28, before = daily[-28:], daily[-56:-28]
    trend = rate(28) - sum(before) / len(before) / scale if len(before) >= 14 else 0.0
    weeks = [sum(daily[i - 7 : i]) for i in range(n, 6, -7)]  # whole weeks, from the cut day
    week_mean = sum(weeks) / len(weeks)
    week_sd = (sum((w - week_mean) ** 2 for w in weeks) / len(weeks)) ** 0.5
    # Spending at each place of the 7-day cycle (0 = the cut day's weekday), so the days
    # ahead get the user's own weekly rhythm without knowing which day is Saturday
    slot_sum, slot_n = [0.0] * 7, [0] * 7
    for i, v in enumerate(daily):
        slot = (i - (n - 1)) % 7
        slot_sum[slot] += v
        slot_n[slot] += 1
    profile = [slot_sum[s] / slot_n[s] / scale for s in range(7)]
    spent_days = sorted(v for v in daily if v > 0)
    incomes = sorted({int(d) for d in income_days_ago if 0 <= d < n})
    since = incomes[0] if incomes else n
    gaps = sorted(b - a for a, b in zip(incomes, incomes[1:], strict=False))
    gap = gaps[len(gaps) // 2] if gaps else 0
    categories = [c for c in category_totals_28 if c > 0]
    values = {
        "horizon": float(horizon),
        "history_share": n / HISTORY_DAYS,
        "rate_7": rate(7),
        "rate_14": rate(14),
        "rate_28": rate(28),
        "trend_28": trend,
        "active_28": sum(v > 0 for v in last_28) / 28,
        "max_day_28": max(last_28) / scale,
        "median_day": spent_days[len(spent_days) // 2] / scale,
        "week_cv": week_sd / week_mean if week_mean > 0 else 0.0,
        "cycle_ahead": sum(profile[j % 7] for j in range(1, horizon + 1)) / horizon,
        "since_income": min(since, 60) / 30,
        "income_ahead": 1.0 if gap and since + horizon >= gap else 0.0,
        "top_category_28": max(categories) / sum(categories) if categories else 0.0,
    }
    return [values[f] for f in FEATURES], scale


# --- shared features: end ---

# %% [markdown]
# ## Reading a shard, finding the income_flag codes

# %%
FIELDS = ["app_id", "amnt", "currency", "operation_kind", "card_type", "operation_type",
          "operation_type_group", "ecommerce_flag", "payment_system", "income_flag", "mcc",
          "country", "city", "mcc_category", "day_of_week", "hour", "days_before",
          "weekofyear", "hour_diff", "transaction_number"]  # fmt: skip
F = {name: i for i, name in enumerate(FIELDS)}


def read_shard(path):
    """(app_ids, values (n_tx, 20) float64, counts) of one parquet shard."""
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    table = pq.read_table(path)
    seq_col = "transactions" if "transactions" in table.column_names else "history"
    seq = table.column(seq_col).combine_chunks()
    counts = pc.list_value_length(seq).fill_null(0).to_numpy(zero_copy_only=False)
    inner = pc.list_flatten(seq)
    values = pc.list_flatten(inner).to_numpy(zero_copy_only=False).astype(np.float64)
    app_id = table.column("app_id").to_numpy(zero_copy_only=False)
    return app_id, values.reshape(-1, len(FIELDS)), counts


def flag_table(values):
    codes, n = np.unique(values[:, F["income_flag"]].astype(int), return_counts=True)
    amnt = values[:, F["amnt"]]
    flags = values[:, F["income_flag"]].astype(int)
    return pd.DataFrame({"code": codes, "transactions": n, "share": n / n.sum(),
                         "amnt_median": [float(np.median(amnt[flags == c])) for c in codes],
                         "amnt_p95": [float(np.quantile(amnt[flags == c], 0.95)) for c in codes]})  # fmt: skip


# %% [markdown]
# ## One user → samples (cut day, horizon): features, target, baselines

# %%
def user_samples(app_id, v, spend_code, income_code, rng):
    """v: the user's transactions (n, 20). Cut c = a value of days_before: the history is
    days_before in [c, c+90], the target the spending of days_before in [c-N, c-1]."""
    age = v[:, F["days_before"]].astype(int)
    flags = v[:, F["income_flag"]].astype(int)
    amnt = v[:, F["amnt"]]
    cat = v[:, F["mcc_category"]].astype(int)
    oldest = int(age.max())
    spend = flags == spend_code
    daily_by_age = np.bincount(age[spend], weights=amnt[spend], minlength=oldest + 1)
    income_ages = np.unique(age[flags == income_code]) if income_code is not None else []
    top = max(HORIZONS)
    # The account must still be used after the horizon: a card left in a drawer is not a
    # student who spends nothing (min age of any transaction below c - top)
    newest = int(age.min())
    lo, hi = top + newest + 1, oldest - MIN_DAYS + 1
    if hi < lo:
        return []
    out = []
    for c in rng.sample(range(lo, hi + 1), min(CUTS_PER_USER, hi - lo + 1)):
        hist_ages = range(min(c + HISTORY_DAYS - 1, oldest), c - 1, -1)  # oldest first
        daily = [float(daily_by_age[a]) for a in hist_ages]
        in_28 = spend & (age >= c) & (age <= c + 27)
        cats = np.bincount(cat[in_28], weights=amnt[in_28]) if in_28.any() else []
        incomes = [int(a - c) for a in income_ages if a >= c]
        for n in HORIZONS:
            got = spend_features(daily, n, incomes, list(cats))
            if got is None:
                continue
            row, scale = got
            future = float(daily_by_age[c - n : c].sum())
            y = future / (scale * n)
            out.append([app_id, c, *row, y, *baselines(daily, n, scale, rng)])
    return out


def baselines(daily, n, scale, rng):
    """In the target's unit (spend per day / scale):
    usual = median of the past non-overlapping n-day windows (≈ "median of past months");
    pace = mean of the last n days (≈ "spending so far × days"); boot = 15/50/85th
    percentile of whole weeks drawn at random from the last 13 weeks (the app today)."""
    d = np.asarray(daily)
    windows = [d[i - n : i].sum() / n for i in range(len(d), n - 1, -n)]
    usual = float(np.median(windows) if windows else d.mean()) / scale
    pace = float(d[-n:].mean()) / scale
    recent = d[-91:]
    starts = len(recent) - 6
    weeks_needed = -(-n // 7)
    draws = []
    for _ in range(BOOT_DRAWS):
        total = 0.0
        for w in range(weeks_needed):
            s = rng.randrange(starts)
            take = min(7, n - 7 * w)
            total += recent[s : s + take].sum()
        draws.append(total / (scale * n))
    q15, q50, q85 = np.quantile(draws, [0.15, 0.5, 0.85])
    return [usual, pace, float(q15), float(q50), float(q85)]


COLUMNS = (["app_id", "cut"] + FEATURES + ["y", "base_usual", "base_pace", "boot_q15",
           "boot_q50", "boot_q85"])  # fmt: skip


def shard_samples(path, spend_code, income_code, seed):
    t = time.time()
    app_id, values, counts = read_shard(path)
    ends = np.cumsum(counts)
    starts = ends - counts
    rng = random.Random(seed)
    users = [i for i in range(len(counts)) if counts[i] >= MIN_TX]
    rows = []
    for i in rng.sample(users, min(USERS_PER_SHARD, len(users))):
        rows += user_samples(int(app_id[i]), values[starts[i] : ends[i]], spend_code,
                             income_code, rng)  # fmt: skip
    df = pd.DataFrame(rows, columns=COLUMNS)
    out_path = Path(RAW_DIR) / (Path(path).stem + "_samples.parquet")
    df.to_parquet(out_path, index=False)
    os.remove(path)
    return str(out_path), {"shard": Path(path).name, "users": len(users), "rows": len(df),
                           "seconds": round(time.time() - t, 1)}  # fmt: skip


def download(name):
    from huggingface_hub import hf_hub_download

    for attempt in range(4):
        try:
            return hf_hub_download(REPO, name, repo_type="dataset", local_dir=RAW_DIR)
        except Exception as error:
            log(f"download {name} failed ({error}); retry {attempt + 1}")
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"could not download {name}")


# %% [markdown]
# ## Data checks (read after the SMOKE run)
# The first shard decides which `income_flag` code is spending and which is income. Spending
# should be by far the most frequent. Also look at `amnt`: if it looks log-scaled (all values
# in a narrow band), sums of amounts are not sums of money; the report must say so.

# %%
shards = [f"train_{i:03d}.parquet" for i in range(N_SHARDS)]
first = download(shards[0])
_, v0, _ = read_shard(first)
FLAGS = flag_table(v0)
log("income_flag codes\n" + FLAGS.to_string(index=False))
amnt_q = np.quantile(v0[:, F["amnt"]], [0, 0.01, 0.25, 0.5, 0.75, 0.99, 1]).round(4).tolist()
log("amnt quantiles 0/1/25/50/75/99/100%:", amnt_q)
log("days_before range:", int(v0[:, F["days_before"]].min()), int(v0[:, F["days_before"]].max()))
order = FLAGS.sort_values("transactions", ascending=False)["code"].tolist()
SPEND = SPEND_CODE if SPEND_CODE is not None else order[0]
INCOME = INCOME_CODE if INCOME_CODE is not None else (order[1] if len(order) > 1 else None)
log(f"spending code = {SPEND}, income code = {INCOME}")
del v0

# %% [markdown]
# ## Build the samples in parallel

# %%
sample_files, shard_stats = [], []
with ThreadPoolExecutor(DL_WORKERS) as dl, ProcessPoolExecutor(FEAT_WORKERS) as pool:
    jobs = [pool.submit(shard_samples, first, SPEND, INCOME, SEED)]
    pending = {dl.submit(download, s): k for k, s in enumerate(shards[1:], start=1)}
    for fut in as_completed(pending):
        jobs.append(pool.submit(shard_samples, fut.result(), SPEND, INCOME, SEED + pending[fut]))
    for fut in as_completed(jobs):
        path, stat = fut.result()
        sample_files.append(path)
        shard_stats.append(stat)
        log("samples", stat)

data = pd.concat([pd.read_parquet(f) for f in sorted(sample_files)], ignore_index=True)
log("samples", data.shape, "users", data["app_id"].nunique())
log("target y (spend per day / own mean) quantiles:",
    data["y"].quantile([0.01, 0.15, 0.5, 0.85, 0.99]).round(3).tolist())  # fmt: skip

# %% [markdown]
# ## User-level split: one user's cuts all go to the same part

# %%
part = (data["app_id"].map(lambda a: int(hashlib.md5(str(a).encode()).hexdigest(), 16) % 100))
data["part"] = np.where(part < 70, "train", np.where(part < 85, "valid", "test"))
log(data["part"].value_counts().to_dict())
train, valid, test = (data[data["part"] == p] for p in ("train", "valid", "test"))

# %% [markdown]
# ## Train the three quantile models

# %%
import lightgbm as lgb

PARAMS = {"objective": "quantile", "learning_rate": 0.05, "num_leaves": 63,
          "min_data_in_leaf": 200, "feature_fraction": 0.9, "bagging_fraction": 0.8,
          "bagging_freq": 1, "lambda_l2": 1.0, "verbose": -1, "seed": SEED,
          "num_threads": os.cpu_count()}  # fmt: skip
models = {}
for name, alpha in QUANTILES.items():
    params = {**PARAMS, "alpha": alpha, "metric": "quantile"}
    dtrain = lgb.Dataset(train[FEATURES].to_numpy(), train["y"].to_numpy())
    dvalid = lgb.Dataset(valid[FEATURES].to_numpy(), valid["y"].to_numpy(), reference=dtrain)
    models[name] = lgb.train(params, dtrain, 3000, valid_sets=[dvalid],
                             callbacks=[lgb.early_stopping(100), lgb.log_evaluation(200)])  # fmt: skip
    log(name, "best iteration", models[name].best_iteration)

# %% [markdown]
# ## Test: pinball loss, coverage of the "7 in 10" range, error of the middle
# Same unit as the target. MAPE only counts samples with y >= 0.1 (a horizon with almost no
# spending makes any percentage error explode); WAPE = sum |error| / sum y counts them all.

# %%
pred = np.sort(np.column_stack([np.clip(models[q].predict(test[FEATURES].to_numpy(),
               num_iteration=models[q].best_iteration), 0, None)
               for q in QUANTILES]), axis=1)  # fmt: skip
test = test.assign(m_q15=pred[:, 0], m_q50=pred[:, 1], m_q85=pred[:, 2])


def pinball(y, q, alpha):
    d = y - q
    return float(np.mean(np.maximum(alpha * d, (alpha - 1) * d)))


def scores(df, low, mid, high):
    y = df["y"].to_numpy()
    keep = y >= 0.1
    return {
        "n": int(len(df)),
        "pinball_mean": np.mean([pinball(y, df[c].to_numpy(), a)
                                 for c, a in ((low, 0.15), (mid, 0.5), (high, 0.85))]),
        "coverage": float(np.mean((df[low] <= y) & (y <= df[high]))),
        "mape": float(100 * np.mean(np.abs(df[mid].to_numpy()[keep] - y[keep]) / y[keep])),
        "wape": float(100 * np.abs(df[mid] - y).sum() / y.sum()),
    }  # fmt: skip


def point(df, col):
    y = df["y"].to_numpy()
    keep = y >= 0.1
    return {"mape": float(100 * np.mean(np.abs(df[col].to_numpy()[keep] - y[keep]) / y[keep])),
            "wape": float(100 * np.abs(df[col] - y).sum() / y.sum()),
            "pinball_q50": pinball(y, df[col].to_numpy(), 0.5)}  # fmt: skip


METRICS = {}
for n in HORIZONS:
    part_n = test[test["horizon"] == n]
    METRICS[f"h{n}"] = {
        "lgbm": scores(part_n, "m_q15", "m_q50", "m_q85"),
        "boot_weeks": scores(part_n, "boot_q15", "boot_q50", "boot_q85"),
        "naive_usual": point(part_n, "base_usual"),
        "naive_pace": point(part_n, "base_pace"),
    }
    log(f"horizon {n}", json.dumps(METRICS[f"h{n}"], indent=1))

# %% [markdown]
# ## Is the gain real? Paired bootstrap over users (WAPE of the middle, horizon 30)

# %%
h = test[test["horizon"] == 30]
err = h.assign(e_m=(h["m_q50"] - h["y"]).abs(), e_u=(h["base_usual"] - h["y"]).abs(),
               e_p=(h["base_pace"] - h["y"]).abs()).groupby("app_id")[["y", "e_m", "e_u", "e_p"]].sum()  # fmt: skip
rng = np.random.default_rng(SEED)
diffs = {"vs_usual": [], "vs_pace": []}
arr = err.to_numpy()
for _ in range(1000):
    s = arr[rng.integers(0, len(arr), len(arr))]
    diffs["vs_usual"].append(100 * (s[:, 1].sum() - s[:, 2].sum()) / s[:, 0].sum())
    diffs["vs_pace"].append(100 * (s[:, 1].sum() - s[:, 3].sum()) / s[:, 0].sum())
GAIN = {k: [round(float(np.quantile(v, q)), 2) for q in (0.025, 0.5, 0.975)]
        for k, v in diffs.items()}  # fmt: skip
log("WAPE(lgbm) - WAPE(baseline), points, 95% CI (negative = lgbm better):", GAIN)

importance = pd.Series(models["q50"].feature_importance("gain"), index=FEATURES)
importance = (importance / importance.sum()).sort_values(ascending=False).round(3)
log("feature importance (gain, q50)\n" + importance.to_string())

# %% [markdown]
# ## Export: copy `spend_q*.txt` and `spend_forecast.json` to
# `backend/alune/ml/artifacts/forecast/`, then `FORECAST_IMPL=lgbm`.

# %%
version = time.strftime("%Y%m%d") + ("-smoke" if SMOKE else "")
meta = {"version": version, "features": FEATURES, "horizons": list(HORIZONS),
        "target": "spend over horizon / (mean daily spend of the last <=91 days * horizon)",
        "models": {}, "metrics_test": METRICS, "paired_gain_h30": GAIN,
        "data": {"shards": N_SHARDS, "users": int(data["app_id"].nunique()),
                 "samples": int(len(data)), "parts": data["part"].value_counts().to_dict(),
                 "spend_code": int(SPEND), "income_code": None if INCOME is None else int(INCOME),
                 "amnt_quantiles": amnt_q},
        "env": ENV}  # fmt: skip
for name, booster in models.items():
    text = booster.model_to_string(num_iteration=booster.best_iteration).encode("utf-8")
    Path(f"{OUT}/spend_{name}.txt").write_bytes(text)
    meta["models"][name] = {"file": f"spend_{name}.txt", "sha256": hashlib.sha256(text).hexdigest(),
                            "best_iteration": booster.best_iteration}  # fmt: skip
Path(f"{OUT}/spend_forecast.json").write_text(json.dumps(meta, indent=1, default=float))

lines = ["# Spend forecast on Alfa (test set, user-level split)", "",
         f"Version {version}. {meta['data']['users']} users, {len(data)} samples. Unit: spend "
         "per day / the user's own mean daily spend.", "",
         "| Horizon | Method | Pinball (mean of 3) | Coverage 15–85 | MAPE (y≥0.1) | WAPE |",
         "|---|---|---|---|---|---|"]  # fmt: skip
for n in HORIZONS:
    for method, m in METRICS[f"h{n}"].items():
        if "coverage" in m:
            pin, cov = f"{m['pinball_mean']:.4f}", f"{100 * m['coverage']:.0f}%"
        else:
            pin, cov = f"{m['pinball_q50']:.4f} (q50 only)", "–"
        lines.append(f"| {n} | {method} | {pin} | {cov} | {m['mape']:.1f}% | {m['wape']:.1f}% |")
lines += ["", f"Paired bootstrap, h=30, WAPE lgbm − baseline (95% CI, points): {GAIN}", "",
          "Feature importance (gain, q50):", "", "```", importance.to_string(), "```"]  # fmt: skip
Path(f"{OUT}/REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
log("\n".join(lines))
LOG.close()
archive = shutil.make_archive("/kaggle/working/alune_forecast_output", "zip", OUT)
print("download", archive)
