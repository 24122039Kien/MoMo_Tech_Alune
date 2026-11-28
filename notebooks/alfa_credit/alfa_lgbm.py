# %% [markdown]
# # Alune: credit default model on Alfa Card Transactions (notebook 1/2)
#
# **Data:** [mllab/alfa_ct](https://huggingface.co/datasets/mllab/alfa_ct), card transaction
# histories of Alfa-Bank clients before a loan, with a default flag. License **CC BY 4.0**.
# 50 parquet shards, 8.27 GB. Amounts are normalized and categories are ID codes.
#
# **What this notebook does**
# 1. Downloads the shards from Hugging Face and builds ~120 features per application, in
#    parallel (downloads in threads, features in processes, each shard deleted once done).
# 2. Trains logistic regression (baseline) and LightGBM: 5-fold CV + holdout test,
#    isotonic calibration, bootstrap confidence intervals, feature contributions.
# 3. Trains a second LightGBM on the **portable** features only: the ones Alune can also
#    compute from a student's wallet (timing, frequency, regularity). This is the one the
#    app uses; the full model is the reference.
#
# **Before running:** Settings → Internet **On** (phone verification the first time).
# Accelerator: none needed (CPU). Run with `SMOKE = True` first (2 shards, ~5 min), check
# the "Schema checks" cell, then set `SMOKE = False` and "Save & Run All".
#
# **Outputs** (`/kaggle/working/output/`, download `alune_alfa_output.zip`): see the last cell.

# %%
# ===== Configuration =====
SMOKE = True  # True: 2 shards to test the pipeline; False: all 50 shards
N_SHARDS = 2 if SMOKE else 50
DL_WORKERS = 6  # parallel downloads
FEAT_WORKERS = 4  # parallel feature processes (each needs ~3 GB RAM)
SEED = 42
TEST_SIZE = 0.2
N_FOLDS = 5
OPTUNA_TRIALS = 0 if SMOKE else 25  # 0 = skip tuning
OPTUNA_TIMEOUT_S = 40 * 60
BOOTSTRAP = 300

REPO = "mllab/alfa_ct"
RAW_DIR = "/tmp/alfa_raw"
OUT = "/kaggle/working/output"

# %%
import json
import os
import platform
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


def env_report() -> dict:
    info = {"python": sys.version.split()[0], "platform": platform.platform(),
            "cpus": os.cpu_count()}  # fmt: skip
    for name in ["numpy", "pandas", "pyarrow", "sklearn", "lightgbm", "optuna", "matplotlib",
                 "huggingface_hub"]:  # fmt: skip
        try:
            info[name] = __import__(name).__version__
        except Exception:
            info[name] = "MISSING"
    try:
        info["ram_gb"] = round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9, 1)
    except Exception:
        pass
    info["disk_free_gb_tmp"] = round(shutil.disk_usage("/tmp").free / 1e9, 1)
    info["disk_free_gb_working"] = round(shutil.disk_usage("/kaggle/working").free / 1e9, 1)
    return info


ENV = env_report()
log("environment", json.dumps(ENV))
if ENV["huggingface_hub"] == "MISSING":
    os.system(f"{sys.executable} -m pip install -q huggingface_hub")

# %% [markdown]
# ## Feature functions
# One row per application. Field order of each transaction comes from the dataset card.
# Category values are ID codes whose meaning is not published, so for low-cardinality
# fields we compute the share of each code, and for high-cardinality fields the number of
# distinct values. Features are computed with numpy group operations (no Python loop over
# transactions).

# %%
FIELDS = ["app_id", "amnt", "currency", "operation_kind", "card_type", "operation_type",
          "operation_type_group", "ecommerce_flag", "payment_system", "income_flag", "mcc",
          "country", "city", "mcc_category", "day_of_week", "hour", "days_before",
          "weekofyear", "hour_diff", "transaction_number"]  # fmt: skip
F = {name: i for i, name in enumerate(FIELDS)}
SHARE_FIELDS = {"currency": 6, "operation_kind": 8, "operation_type_group": 6,
                "ecommerce_flag": 6, "payment_system": 8, "income_flag": 4,
                "mcc_category": 16, "day_of_week": 8}  # code 0..cap-1, larger codes -> "other"
NUNIQUE_FIELDS = ["mcc", "city", "country", "card_type", "operation_type", "mcc_category",
                  "currency"]  # fmt: skip
WINDOWS = [30, 90, 180, 365]

# Features Alune can also compute from a student's wallet: timing, frequency and
# regularity, which do not depend on the bank's amount scale or category codes.
# amnt_cv assumes the normalization is a linear rescaling (stated in the report).
PORTABLE = ["tx_per_day", "active_day_ratio", "active_week_ratio", "db_min", "db_span",
            "share_30", "share_90", "trend_30_vs_180", "trend_90_vs_365", "night_share",
            "hour_mean", "hd_log_mean", "hd_cv", "burst_share", "amnt_cv",
            "amnt_share_30"]  # fmt: skip


def featurize_arrays(v: np.ndarray, counts: np.ndarray) -> dict:
    """v: (n_transactions, 20) in FIELDS order, grouped by application; counts: per app."""
    n = len(counts)
    counts = counts.astype(np.int64)
    idx = np.repeat(np.arange(n), counts)
    cnt = counts.astype(float)
    safe = np.where(cnt > 0, cnt, np.nan)
    starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
    nz = counts > 0
    out: dict[str, np.ndarray] = {}

    def gsum(x):
        return np.bincount(idx, weights=x.astype(float), minlength=n)

    def gmean(x):
        return gsum(x) / safe

    def gstd(x):
        m = gmean(x)
        return np.sqrt(np.maximum(gsum(x.astype(float) ** 2) / safe - m**2, 0))

    def greduce(ufunc, x):
        res = np.full(n, np.nan)
        if nz.any():
            res[nz] = ufunc.reduceat(x, starts[nz])
        return res

    def gnunique(x):
        key = idx * 10_000_000 + (x.astype(np.int64) + 2)
        apps = np.unique(key) // 10_000_000
        return np.bincount(apps, minlength=n).astype(float)

    col = lambda name: v[:, F[name]]  # noqa: E731

    out["n_tx"] = cnt
    out["log_n_tx"] = np.log1p(cnt)

    amnt = col("amnt")
    out["amnt_mean"] = gmean(amnt)
    out["amnt_std"] = gstd(amnt)
    out["amnt_max"] = greduce(np.maximum, amnt)
    out["amnt_min"] = greduce(np.minimum, amnt)
    out["amnt_cv"] = out["amnt_std"] / np.where(out["amnt_mean"] > 0, out["amnt_mean"], np.nan)
    out["amnt_missing_share"] = gmean((amnt == 0).astype(float))
    total_amnt = gsum(amnt)
    safe_amnt = np.where(total_amnt > 0, total_amnt, np.nan)

    db = col("days_before")
    out["db_min"] = greduce(np.minimum, db)
    out["db_max"] = greduce(np.maximum, db)
    out["db_span"] = out["db_max"] - out["db_min"]
    out["tx_per_day"] = cnt / (out["db_span"] + 1)
    out["active_days"] = gnunique(db)
    out["active_day_ratio"] = out["active_days"] / (out["db_span"] + 1)
    for w in WINDOWS:
        inside = (db <= w).astype(float)
        out[f"n_{w}"] = gsum(inside)
        out[f"share_{w}"] = out[f"n_{w}"] / safe
    out["trend_30_vs_180"] = (out["n_30"] / 30) / (out["n_180"] / 180 + 1e-9)
    out["trend_90_vs_365"] = (out["n_90"] / 90) / (out["n_365"] / 365 + 1e-9)
    out["amnt_share_30"] = gsum(amnt * (db <= 30)) / safe_amnt

    hour = col("hour")
    out["hour_mean"] = gmean(hour)
    out["night_share"] = gmean(((hour >= 0) & (hour <= 5)).astype(float))

    hd = col("hour_diff")
    valid = hd >= 0
    n_valid = gsum(valid.astype(float))
    safe_valid = np.where(n_valid > 0, n_valid, np.nan)
    hd0 = np.where(valid, hd, 0.0)
    hd_mean = gsum(hd0) / safe_valid
    hd_std = np.sqrt(np.maximum(gsum(hd0**2) / safe_valid - hd_mean**2, 0))
    out["hd_mean"] = hd_mean
    out["hd_cv"] = hd_std / np.where(hd_mean > 0, hd_mean, np.nan)
    out["hd_log_mean"] = gsum(np.log1p(hd0)) / safe_valid
    out["hd_max"] = greduce(np.maximum, np.where(valid, hd, -1.0))
    out["burst_share"] = gsum((valid & (hd < 1)).astype(float)) / safe_valid

    out["active_weeks"] = gnunique(col("weekofyear"))
    out["active_week_ratio"] = out["active_weeks"] / np.maximum((out["db_span"] + 1) / 7, 1)

    for name in NUNIQUE_FIELDS:
        out[f"nuniq_{name}"] = gnunique(col(name))

    for name, cap in SHARE_FIELDS.items():
        codes = col(name).astype(np.int64)
        for k in range(cap):
            out[f"share_{name}_{k}"] = gmean((codes == k).astype(float))
        out[f"share_{name}_other"] = gmean((codes >= cap).astype(float))

    flags = col("income_flag").astype(np.int64)
    for k in range(SHARE_FIELDS["income_flag"]):
        out[f"amnt_share_income_flag_{k}"] = gsum(amnt * (flags == k)) / safe_amnt

    # where the money goes: amount share and mean amount per store category
    cats = col("mcc_category").astype(np.int64)
    for k in range(SHARE_FIELDS["mcc_category"]):
        inside = cats == k
        out[f"amnt_share_mcc_category_{k}"] = gsum(amnt * inside) / safe_amnt
        n_k = gsum(inside.astype(float))
        out[f"amnt_mean_mcc_category_{k}"] = gsum(amnt * inside) / np.where(n_k > 0, n_k, np.nan)
    # recent spending against the usual level, per window
    for w in WINDOWS:
        inside = db <= w
        n_w = gsum(inside.astype(float))
        out[f"amnt_mean_{w}"] = gsum(amnt * inside) / np.where(n_w > 0, n_w, np.nan)
        out[f"amnt_max_{w}"] = greduce(np.maximum, np.where(inside, amnt, -np.inf))
        out[f"amnt_max_{w}"][~np.isfinite(out[f"amnt_max_{w}"])] = np.nan
    out["amnt_mean_30_vs_all"] = out["amnt_mean_30"] / np.where(out["amnt_mean"] > 0, out["amnt_mean"], np.nan)

    out["tx_number_max"] = greduce(np.maximum, col("transaction_number"))
    # sanity: the app_id stored inside every transaction must be the row's app_id
    out["_inner_app_id_min"] = greduce(np.minimum, col("app_id"))
    out["_inner_app_id_max"] = greduce(np.maximum, col("app_id"))
    return out


# %% [markdown]
# ## Download and build features in parallel

# %%
def read_shard(path: str):
    """(app_id, product, flag, values (n_tx, 20) float64, counts) from one parquet shard."""
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    table = pq.read_table(path)
    names = table.column_names
    seq_col = "transactions" if "transactions" in names else "history"
    seq = table.column(seq_col).combine_chunks()
    counts = pc.list_value_length(seq).fill_null(0).to_numpy(zero_copy_only=False)
    inner = pc.list_flatten(seq)
    lengths = pc.list_value_length(inner).to_numpy(zero_copy_only=False)
    if len(lengths) and not (lengths == len(FIELDS)).all():
        raise ValueError(f"{path}: transactions with {set(lengths.tolist())} fields, expected 20")
    values = pc.list_flatten(inner).to_numpy(zero_copy_only=False).astype(np.float64)
    values = values.reshape(-1, len(FIELDS))
    get = lambda c: table.column(c).to_numpy(zero_copy_only=False)  # noqa: E731
    return get("app_id"), get("product"), get("flag"), values, counts, names


def shard_features(path: str) -> dict:
    t = time.time()
    app_id, product, flag, values, counts, names = read_shard(path)
    feats = featurize_arrays(values, counts)
    df = pd.DataFrame(feats)
    df.insert(0, "app_id", app_id.astype(np.int64))
    df.insert(1, "product", product.astype(np.int64))
    df.insert(2, "flag", flag.astype(np.int64))
    inner_ok = ((df["_inner_app_id_min"] == df["app_id"]) & (df["_inner_app_id_max"] == df["app_id"])
                | df["n_tx"].eq(0)).mean()  # fmt: skip
    df = df.drop(columns=["_inner_app_id_min", "_inner_app_id_max"])
    stats = {"shard": Path(path).name, "apps": len(df), "transactions": int(counts.sum()),
             "columns": names, "inner_app_id_match": float(inner_ok),
             "hour_range": [float(values[:, F["hour"]].min()), float(values[:, F["hour"]].max())],
             "days_before_range": [float(values[:, F["days_before"]].min()),
                                   float(values[:, F["days_before"]].max())],
             "seconds": round(time.time() - t, 1)}  # fmt: skip
    out_path = Path(RAW_DIR) / (Path(path).stem + "_features.parquet")
    df.to_parquet(out_path, index=False)
    os.remove(path)  # keep the disk small
    return {"features": str(out_path), "stats": stats}


def download(name: str) -> str:
    from huggingface_hub import hf_hub_download

    for attempt in range(4):
        try:
            return hf_hub_download(REPO, name, repo_type="dataset", local_dir=RAW_DIR)
        except Exception as error:  # network hiccup: retry with backoff
            log(f"download {name} failed ({error}); retry {attempt + 1}")
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"could not download {name}")


shards = [f"train_{i:03d}.parquet" for i in range(N_SHARDS)]
feature_files, shard_stats = [], []
with ThreadPoolExecutor(DL_WORKERS) as dl, ProcessPoolExecutor(FEAT_WORKERS) as fe:
    pending = {dl.submit(download, s): s for s in shards}
    feats = []
    for fut in as_completed(pending):
        path = fut.result()
        log("downloaded", Path(path).name, f"{os.path.getsize(path) / 1e6:.0f} MB")
        feats.append(fe.submit(shard_features, path))
    for fut in as_completed(feats):
        res = fut.result()
        feature_files.append(res["features"])
        shard_stats.append(res["stats"])
        s = res["stats"]
        log("features", s["shard"], f"{s['apps']} apps", f"{s['transactions']} tx", f"{s['seconds']}s")

data = pd.concat([pd.read_parquet(f) for f in sorted(feature_files)], ignore_index=True)
data = data.sort_values("app_id").reset_index(drop=True)
data.to_parquet(f"{OUT}/features.parquet", index=False)
log("feature table", data.shape)

# %% [markdown]
# ## Schema checks (read this after the SMOKE run)

# %%
checks = {
    "shards": len(shard_stats),
    "applications": int(len(data)),
    "transactions": int(sum(s["transactions"] for s in shard_stats)),
    "default_rate": float(data["flag"].mean()),
    "duplicate_app_ids": int(data["app_id"].duplicated().sum()),
    "apps_without_transactions": int((data["n_tx"] == 0).sum()),
    "inner_app_id_match_min": min(s["inner_app_id_match"] for s in shard_stats),
    "hour_range": [min(s["hour_range"][0] for s in shard_stats),
                   max(s["hour_range"][1] for s in shard_stats)],
    "days_before_range": [min(s["days_before_range"][0] for s in shard_stats),
                          max(s["days_before_range"][1] for s in shard_stats)],
    "columns_in_parquet": shard_stats[0]["columns"],
    "products": data["product"].value_counts().sort_index().to_dict(),
    "tx_per_app_median": float(data["n_tx"].median()),
}  # fmt: skip
log("schema checks", json.dumps(checks, default=str))
assert checks["duplicate_app_ids"] == 0, "same app_id in two rows"
assert checks["inner_app_id_match_min"] > 0.99, "field order differs from the dataset card"
assert 0 < checks["default_rate"] < 0.5, "unexpected target"
assert checks["hour_range"][1] <= 24, "hour is not 0-23: field order differs from the card"

# %% [markdown]
# ## Train / test split and metrics

# %%
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler

# same split as notebook 2 (GRU): app_ids sorted, stratified, fixed seed
train_ids, test_ids = train_test_split(data["app_id"].to_numpy(), test_size=TEST_SIZE,
                                       random_state=SEED, stratify=data["flag"].to_numpy())  # fmt: skip
pd.DataFrame({"app_id": np.sort(test_ids)}).to_csv(f"{OUT}/test_app_ids.csv", index=False)
train = data[data["app_id"].isin(set(train_ids))].reset_index(drop=True)
test = data[data["app_id"].isin(set(test_ids))].reset_index(drop=True)

ALL = [c for c in data.columns if c not in ("app_id", "flag")]
constant = [c for c in ALL if train[c].nunique(dropna=False) <= 1]
ALL = [c for c in ALL if c not in constant]
PORT = [c for c in PORTABLE if c in ALL]
log("features: all", len(ALL), "portable", len(PORT), "dropped constant", len(constant))
y_tr, y_te = train["flag"].to_numpy(), test["flag"].to_numpy()


def ks(y, p):
    fpr, tpr, _ = roc_curve(y, p)
    return float(np.max(tpr - fpr))


def metrics(y, p) -> dict:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return {"auc": float(roc_auc_score(y, p)), "pr_auc": float(average_precision_score(y, p)),
            "ks": ks(y, p), "brier": float(brier_score_loss(y, p)),
            "logloss": float(log_loss(y, p)), "base_rate": float(np.mean(y))}  # fmt: skip


def bootstrap_ci(y, p, n=BOOTSTRAP, seed=SEED) -> dict:
    rng = np.random.default_rng(seed)
    aucs, praucs = [], []
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        if y[i].min() == y[i].max():
            continue
        aucs.append(roc_auc_score(y[i], p[i]))
        praucs.append(average_precision_score(y[i], p[i]))
    q = lambda a: [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]  # noqa: E731
    return {"auc_95ci": q(aucs), "pr_auc_95ci": q(praucs), "n": len(aucs)}


def calibration_table(y, p, bins=10) -> list:
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    which = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, bins - 1)
    return [{"bin": b, "pred_mean": float(p[which == b].mean()), "obs_rate": float(y[which == b].mean()),
             "n": int((which == b).sum())} for b in range(bins) if (which == b).any()]  # fmt: skip


RESULTS: dict = {"config": {"smoke": SMOKE, "shards": N_SHARDS, "seed": SEED,
                            "test_size": TEST_SIZE, "folds": N_FOLDS},
                 "environment": ENV, "data": checks, "models": {}}  # fmt: skip
folds = list(StratifiedKFold(N_FOLDS, shuffle=True, random_state=SEED).split(train, y_tr))

# %% [markdown]
# ## Baseline: logistic regression (scorecard-like)

# %%
def run_logreg(cols: list, name: str):
    oof = np.zeros(len(train))
    make = lambda: make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),  # noqa: E731
                                 LogisticRegression(max_iter=2000, C=0.5))  # fmt: skip
    for tr, va in folds:
        m = make().fit(train.loc[tr, cols], y_tr[tr])
        oof[va] = m.predict_proba(train.loc[va, cols])[:, 1]
    final = make().fit(train[cols], y_tr)
    p_te = final.predict_proba(test[cols])[:, 1]
    RESULTS["models"][name] = {"features": len(cols), "cv_oof": metrics(y_tr, oof),
                               "test": metrics(y_te, p_te), "test_ci": bootstrap_ci(y_te, p_te)}  # fmt: skip
    lr = final[-1]
    coefs = pd.Series(lr.coef_[0], index=cols).sort_values(key=np.abs, ascending=False)
    coefs.to_csv(f"{OUT}/{name}_coefficients.csv", header=["coef_standardized"])
    log(name, "test", json.dumps(RESULTS["models"][name]["test"]))
    return oof, p_te


lr_oof, lr_te = run_logreg(ALL, "logreg_all")
lr_port_oof, lr_port_te = run_logreg(PORT, "logreg_portable")

# %% [markdown]
# ## LightGBM: optional tuning, 5-fold CV, calibration

# %%
import lightgbm as lgb

BASE = {"objective": "binary", "metric": "auc", "learning_rate": 0.03, "num_leaves": 63,
        "min_child_samples": 100, "feature_fraction": 0.7, "bagging_fraction": 0.8,
        "bagging_freq": 1, "lambda_l2": 1.0, "verbose": -1, "seed": SEED,
        "num_threads": os.cpu_count()}  # fmt: skip


def cv_lgbm(cols, params, folds_used, rounds=5000):
    oof = np.zeros(len(train))
    iters, models = [], []
    for tr, va in folds_used:
        dtr = lgb.Dataset(train.loc[tr, cols], y_tr[tr], categorical_feature=["product"] if "product" in cols else "auto")
        dva = lgb.Dataset(train.loc[va, cols], y_tr[va], reference=dtr)
        m = lgb.train(params, dtr, rounds, valid_sets=[dva],
                      callbacks=[lgb.early_stopping(200, verbose=False)])  # fmt: skip
        oof[va] = m.predict(train.loc[va, cols], num_iteration=m.best_iteration)
        iters.append(m.best_iteration)
        models.append(m)
    return oof, iters, models


tuned = {}
if OPTUNA_TRIALS:
    try:
        import optuna

        optuna.logging.set_verbosity(optuna.logging.WARNING)
        quick = folds[:3]

        def objective(trial):
            params = {**BASE, "num_leaves": trial.suggest_int("num_leaves", 15, 255, log=True),
                      "min_child_samples": trial.suggest_int("min_child_samples", 20, 500, log=True),
                      "feature_fraction": trial.suggest_float("feature_fraction", 0.4, 1.0),
                      "lambda_l2": trial.suggest_float("lambda_l2", 1e-3, 30, log=True),
                      "learning_rate": 0.05}  # fmt: skip
            oof, _, _ = cv_lgbm(ALL, params, quick, rounds=3000)
            idx = np.concatenate([va for _, va in quick])
            return roc_auc_score(y_tr[idx], oof[idx])

        study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=SEED))
        study.optimize(objective, n_trials=OPTUNA_TRIALS, timeout=OPTUNA_TIMEOUT_S)
        tuned = study.best_params
        RESULTS["optuna"] = {"best_params": tuned, "best_cv_auc": study.best_value,
                             "trials": len(study.trials)}  # fmt: skip
        log("optuna best", json.dumps(RESULTS["optuna"]))
    except ImportError:
        log("optuna not installed: default parameters")
PARAMS = {**BASE, **tuned}


def run_lgbm(cols, name):
    """Test and app predictions = mean of the 5 fold models, the same models whose
    out-of-fold predictions fit the calibrator (a refit on all data would be a different
    model than the one calibrated)."""
    oof, iters, models = cv_lgbm(cols, PARAMS, folds)
    p_te = np.mean([m.predict(test[cols], num_iteration=m.best_iteration) for m in models], axis=0)
    iso = IsotonicRegression(out_of_bounds="clip", y_min=1e-4, y_max=1 - 1e-4).fit(oof, y_tr)
    p_te_cal = iso.predict(p_te)
    contrib = np.mean([m.predict(test[cols], num_iteration=m.best_iteration, pred_contrib=True)[:, :-1]
                       for m in models], axis=0)  # fmt: skip
    importance = pd.DataFrame({"feature": cols, "mean_abs_contribution": np.abs(contrib).mean(0),
                               "gain": np.mean([m.feature_importance("gain") for m in models], axis=0)}).sort_values(
        "mean_abs_contribution", ascending=False)  # fmt: skip
    importance.to_csv(f"{OUT}/{name}_feature_importance.csv", index=False)
    for k, m in enumerate(models):
        m.save_model(f"{OUT}/{name}_fold{k}.txt", num_iteration=m.best_iteration)
    with open(f"{OUT}/{name}_calibrator.json", "w") as fh:  # loadable without sklearn
        json.dump({"x": iso.X_thresholds_.tolist(), "y": iso.y_thresholds_.tolist()}, fh)
    with open(f"{OUT}/{name}_features.json", "w") as fh:
        json.dump({"features": cols, "folds": len(models),
                   "combine": "mean of raw fold predictions, then calibrator"}, fh)  # fmt: skip
    RESULTS["models"][name] = {
        "features": len(cols), "fold_best_iterations": iters,
        "cv_oof": metrics(y_tr, oof), "test_raw": metrics(y_te, p_te),
        "test": metrics(y_te, p_te_cal), "test_ci": bootstrap_ci(y_te, p_te_cal),
        "calibration_test": calibration_table(y_te, p_te_cal),
        "top_features": importance.head(15)["feature"].tolist(),
    }  # fmt: skip
    log(name, "test", json.dumps(RESULTS["models"][name]["test"]))
    return oof, p_te_cal


gbm_oof, gbm_te = run_lgbm(ALL, "lgbm_all")
gbm_port_oof, gbm_port_te = run_lgbm(PORT, "lgbm_portable")

# %% [markdown]
# ## Is one model really better? Paired bootstrap of the AUC difference
# Same resampled test applications for both models; the difference is significant when
# its 95% interval excludes 0.

# %%
TEST_PREDS = {"logreg_all": lr_te, "logreg_portable": lr_port_te, "lgbm_all": gbm_te, "lgbm_portable": gbm_port_te}


def paired_auc(a, b, n=BOOTSTRAP):
    rng = np.random.default_rng(SEED)
    diffs = []
    for _ in range(n):
        i = rng.integers(0, len(y_te), len(y_te))
        if y_te[i].min() == y_te[i].max():
            continue
        diffs.append(roc_auc_score(y_te[i], TEST_PREDS[a][i]) - roc_auc_score(y_te[i], TEST_PREDS[b][i]))
    diffs = np.array(diffs)
    return {"a": a, "b": b, "auc_diff": float(roc_auc_score(y_te, TEST_PREDS[a]) - roc_auc_score(y_te, TEST_PREDS[b])),
            "ci95": [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))],
            "p_one_sided": float(np.mean(diffs <= 0))}  # fmt: skip


RESULTS["paired_comparisons"] = [paired_auc(a, b) for a, b in [
    ("lgbm_all", "logreg_all"), ("lgbm_all", "lgbm_portable"), ("lgbm_portable", "logreg_portable")]]  # fmt: skip
print(pd.DataFrame(RESULTS["paired_comparisons"]).to_string(index=False))

# %% [markdown]
# ## Plots and report

# %%
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import precision_recall_curve

preds = {"Logistic (all)": lr_te, "Logistic (portable)": lr_port_te,
         "LightGBM (all)": gbm_te, "LightGBM (portable)": gbm_port_te}  # fmt: skip
fig, ax = plt.subplots(1, 2, figsize=(12, 5))
for label, p in preds.items():
    fpr, tpr, _ = roc_curve(y_te, p)
    ax[0].plot(fpr, tpr, label=f"{label} AUC={roc_auc_score(y_te, p):.3f}")
    prec, rec, _ = precision_recall_curve(y_te, p)
    ax[1].plot(rec, prec, label=f"{label} PR-AUC={average_precision_score(y_te, p):.3f}")
ax[0].plot([0, 1], [0, 1], "k--", lw=0.8)
ax[0].set(title="ROC (holdout test)", xlabel="False positive rate", ylabel="True positive rate")
ax[1].axhline(y_te.mean(), color="k", ls="--", lw=0.8)
ax[1].set(title="Precision-recall (holdout test)", xlabel="Recall", ylabel="Precision")
for a in ax:
    a.legend(fontsize=8)
fig.tight_layout()
fig.savefig(f"{OUT}/roc_pr.png", dpi=150)

fig, ax = plt.subplots(figsize=(5, 5))
for name in ["lgbm_all", "lgbm_portable"]:
    t = pd.DataFrame(RESULTS["models"][name]["calibration_test"])
    ax.plot(t["pred_mean"], t["obs_rate"], "o-", label=name)
lim = max(ax.get_xlim()[1], ax.get_ylim()[1])
ax.plot([0, lim], [0, lim], "k--", lw=0.8)
ax.set(title="Calibration (holdout test)", xlabel="Predicted default rate", ylabel="Observed default rate")
ax.legend()
fig.tight_layout()
fig.savefig(f"{OUT}/calibration.png", dpi=150)

fig, ax = plt.subplots(1, 2, figsize=(13, 6))
for a, name in zip(ax, ["lgbm_all", "lgbm_portable"], strict=True):
    imp = pd.read_csv(f"{OUT}/{name}_feature_importance.csv").head(15)[::-1]
    a.barh(imp["feature"], imp["mean_abs_contribution"])
    a.set(title=f"{name}: mean |contribution| (log-odds)")
fig.tight_layout()
fig.savefig(f"{OUT}/feature_contributions.png", dpi=150)

pd.DataFrame({"app_id": test["app_id"], "flag": y_te, **{k: v for k, v in preds.items()}}).to_parquet(
    f"{OUT}/test_predictions.parquet", index=False)  # fmt: skip
pd.DataFrame({"app_id": train["app_id"], "flag": y_tr, "lgbm_all_oof": gbm_oof,
              "lgbm_portable_oof": gbm_port_oof}).to_parquet(f"{OUT}/oof_predictions.parquet", index=False)  # fmt: skip

feature_doc = [{"feature": c, "portable": c in PORT} for c in ALL]
with open(f"{OUT}/feature_list.json", "w") as fh:
    json.dump(feature_doc, fh, indent=1)

RESULTS["runtime_s"] = round(time.time() - T0, 1)
with open(f"{OUT}/metrics.json", "w") as fh:
    json.dump(RESULTS, fh, indent=1, default=str)

rows = []
for name, r in RESULTS["models"].items():
    t, ci = r["test"], r["test_ci"]
    rows.append(f"| {name} | {r['features']} | {t['auc']:.3f} [{ci['auc_95ci'][0]:.3f}, {ci['auc_95ci'][1]:.3f}] "
                f"| {t['pr_auc']:.3f} | {t['ks']:.3f} | {t['brier']:.4f} |")  # fmt: skip
report = f"""# Alfa credit default: results

- Data: {checks['applications']:,} applications, {checks['transactions']:,} transactions,
  default rate {checks['default_rate']:.2%} ({checks['shards']} of 50 shards{' — SMOKE RUN' if SMOKE else ''})
- Split: {1 - TEST_SIZE:.0%} train ({N_FOLDS}-fold CV) / {TEST_SIZE:.0%} holdout test, stratified, seed {SEED}
- LightGBM probabilities are calibrated with isotonic regression fitted on out-of-fold predictions

| Model | Features | Test AUC [95% CI] | PR-AUC | KS | Brier |
|---|---|---|---|---|---|
{chr(10).join(rows)}

Base rate (PR-AUC of a random model): {y_te.mean():.4f}

LightGBM test predictions = mean of the 5 fold models, then isotonic calibration.

## Paired bootstrap of the AUC difference

| A | B | AUC(A) − AUC(B) | 95% CI | p (A not better) |
|---|---|---|---|---|
{chr(10).join(f"| {c['a']} | {c['b']} | {c['auc_diff']:+.4f} | [{c['ci95'][0]:+.4f}, {c['ci95'][1]:+.4f}] | {c['p_one_sided']:.3f} |" for c in RESULTS['paired_comparisons'])}

Possible optimism: the dataset has no client id, so one client with several applications
could appear in both train and test.

**Portable** = features Alune also computes from a wallet (timing, frequency,
regularity). amnt_cv assumes the bank normalized amounts linearly.

Limits: Alfa-Bank clients (Russia), not Vietnamese students; amounts normalized;
category codes have no published meaning.

Runtime: {RESULTS['runtime_s'] / 60:.1f} min. Environment: {json.dumps(ENV)}
"""
Path(f"{OUT}/REPORT.md").write_text(report, encoding="utf-8")
print(report)

# %% [markdown]
# ## Package the outputs
# Download **`/kaggle/working/alune_alfa_output.zip`** from the Output tab.
#
# | File | What it is |
# |---|---|
# | `REPORT.md` | Results table for the slides |
# | `metrics.json` | Every metric, confidence interval, calibration table, config, environment |
# | `lgbm_portable_fold{0..4}.txt` + `_calibrator.json` + `_features.json` | **The model Alune loads**: 5 fold models to average, isotonic thresholds, feature order |
# | `lgbm_all_fold{0..4}.txt` + `_calibrator.json` + `_features.json` | Reference model with every feature |
# | `*_feature_importance.csv`, `logreg_*_coefficients.csv` | What drives the predictions |
# | `roc_pr.png`, `calibration.png`, `feature_contributions.png` | Plots for the slides |
# | `test_predictions.parquet`, `oof_predictions.parquet`, `test_app_ids.csv` | Predictions, for the GRU comparison |
# | `features.parquet` | The feature table (not needed by the app) |
# | `run_log.txt` | Full log |

# %%
LOG.close()
archive = shutil.make_archive("/kaggle/working/alune_alfa_output", "zip", OUT)
print(archive, f"{os.path.getsize(archive) / 1e6:.1f} MB")
for f in sorted(os.listdir(OUT)):
    print(f"{os.path.getsize(os.path.join(OUT, f)) / 1e6:8.2f} MB  {f}")
