# %% [markdown]
# # Alune: credit default on UCI "Default of Credit Card Clients" (Taiwan)
#
# **Data:** [UCI dataset 350](https://archive.ics.uci.edu/dataset/350/default+of+credit+card+clients),
# 30,000 credit card clients in Taiwan, April–September 2005, target = default next month.
# License **CC BY 4.0** (cite Yeh & Lien, 2009). Downloaded directly from UCI (5.3 MB).
#
# Why this dataset next to Alfa: it has **6 months of repayment history** (months late,
# bill, amount paid), the same 6-month window as an Alune wallet, so "late bills" and
# "share of the bill paid" carry over directly.
#
# **Fairness:** sex, marital status and age are **not used** by the models. The notebook
# then checks whether the chosen model behaves differently across those groups.
#
# **Run:** Settings → Internet **On**, Accelerator **None**. About 3–5 minutes.
# Output: `/kaggle/working/alune_taiwan_output.zip`.

# %%
SEED = 42
TEST_SIZE = 0.2
N_FOLDS = 5
BOOTSTRAP = 500
URL = "https://archive.ics.uci.edu/static/public/350/default+of+credit+card+clients.zip"
OUT = "/kaggle/working/output_taiwan"

# %%
import io
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

os.makedirs(OUT, exist_ok=True)
T0 = time.time()


def log(*parts):
    line = f"[{time.time() - T0:6.1f}s] " + " ".join(str(p) for p in parts)
    print(line, flush=True)
    with open(f"{OUT}/run_log.txt", "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


ENV = {"python": sys.version.split()[0], "platform": platform.platform(), "cpus": os.cpu_count()}
for name in ["numpy", "pandas", "sklearn", "lightgbm", "matplotlib"]:
    try:
        ENV[name] = __import__(name).__version__
    except Exception:
        ENV[name] = "MISSING"
log("environment", json.dumps(ENV))

# %% [markdown]
# ## Load

# %%
raw = urllib.request.urlopen(URL, timeout=60).read()
log("downloaded", f"{len(raw) / 1e6:.1f} MB")
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    name = next(n for n in z.namelist() if n.lower().endswith((".xls", ".xlsx")))
    content = z.read(name)
try:
    df = pd.read_excel(io.BytesIO(content), header=1)
except ImportError:  # xlrd missing for .xls
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "xlrd"], check=True)
    df = pd.read_excel(io.BytesIO(content), header=1)

df = df.rename(columns={"default payment next month": "flag", "PAY_0": "PAY_1"})
PAY = [f"PAY_{i}" for i in range(1, 7)]  # 1 = September (most recent) ... 6 = April
BILL = [f"BILL_AMT{i}" for i in range(1, 7)]
PAID = [f"PAY_AMT{i}" for i in range(1, 7)]
assert {"ID", "LIMIT_BAL", "SEX", "EDUCATION", "MARRIAGE", "AGE", "flag", *PAY, *BILL, *PAID} <= set(df.columns), df.columns.tolist()
checks = {"rows": len(df), "default_rate": float(df["flag"].mean()),
          "duplicate_ids": int(df["ID"].duplicated().sum()),
          "pay_status_values": sorted(pd.unique(df[PAY].values.ravel()).tolist())}  # fmt: skip
log("checks", json.dumps(checks))

# %% [markdown]
# ## Features
# Repayment status: -2 no use, -1 paid in full, 0 revolving (minimum paid), 1..9 = months
# late. The payment of month *i* settles the bill of month *i+1* (one month earlier).

# %%
X = pd.DataFrame(index=df.index)
late = df[PAY].clip(lower=0)
X["n_late_months"] = (late > 0).sum(axis=1)
X["max_delay"] = late.max(axis=1)
X["recent_late"] = (df["PAY_1"] > 0).astype(int)
X["late_trend"] = late[["PAY_1", "PAY_2", "PAY_3"]].mean(axis=1) - late[["PAY_4", "PAY_5", "PAY_6"]].mean(axis=1)
ratios = []
for i in range(1, 6):
    bill_prev = df[f"BILL_AMT{i + 1}"]
    r = np.where(bill_prev > 0, df[f"PAY_AMT{i}"] / bill_prev.where(bill_prev > 0), np.nan)
    ratios.append(np.clip(r, 0, 2))
ratios = np.vstack(ratios).T
X["pay_ratio_mean"] = np.nanmean(np.where(np.isnan(ratios), np.nan, ratios), axis=1)
X["pay_ratio_min"] = np.nanmin(np.where(np.isnan(ratios), np.inf, ratios), axis=1)
X.loc[np.isinf(X["pay_ratio_min"]), "pay_ratio_min"] = np.nan
X["n_full_pay"] = (ratios >= 0.99).sum(axis=1)
X["n_no_pay"] = ((ratios == 0) & ~np.isnan(ratios)).sum(axis=1)
limit = df["LIMIT_BAL"].replace(0, np.nan)
util = df[BILL].div(limit, axis=0)
X["util_mean"], X["util_max"], X["util_recent"] = util.mean(axis=1), util.max(axis=1), util["BILL_AMT1"]
X["bill_trend"] = (df["BILL_AMT1"] - df["BILL_AMT6"]) / limit
X["paid_to_limit"] = df[PAID].sum(axis=1) / limit
X["log_limit"] = np.log1p(df["LIMIT_BAL"])
X["education"] = df["EDUCATION"]
for c in PAY + BILL + PAID:
    X[c] = df[c]

PROTECTED = ["SEX", "MARRIAGE", "AGE"]  # never given to the models
# What an Alune wallet can also compute: late bills and how much of each bill was paid
PORTABLE = ["n_late_months", "max_delay", "recent_late", "late_trend", "pay_ratio_mean",
            "pay_ratio_min", "n_full_pay", "n_no_pay"]  # fmt: skip
ALL = list(X.columns)
y = df["flag"].to_numpy()
log("features: all", len(ALL), "portable", len(PORTABLE))

# %%
from sklearn.impute import SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import lightgbm as lgb

idx_tr, idx_te = train_test_split(np.arange(len(df)), test_size=TEST_SIZE, random_state=SEED, stratify=y)
Xtr, Xte = X.iloc[idx_tr].reset_index(drop=True), X.iloc[idx_te].reset_index(drop=True)
ytr, yte = y[idx_tr], y[idx_te]
folds = list(StratifiedKFold(N_FOLDS, shuffle=True, random_state=SEED).split(Xtr, ytr))


def ks(yy, p):
    fpr, tpr, _ = roc_curve(yy, p)
    return float(np.max(tpr - fpr))


def metrics(yy, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return {"auc": float(roc_auc_score(yy, p)), "pr_auc": float(average_precision_score(yy, p)),
            "ks": ks(yy, p), "brier": float(brier_score_loss(yy, p)), "logloss": float(log_loss(yy, p)),
            "base_rate": float(np.mean(yy))}  # fmt: skip


def bootstrap_ci(yy, p, n=BOOTSTRAP):
    rng = np.random.default_rng(SEED)
    a = []
    for _ in range(n):
        i = rng.integers(0, len(yy), len(yy))
        a.append(roc_auc_score(yy[i], p[i]))
    return [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]


RESULTS = {"data": checks, "environment": ENV, "config": {"seed": SEED, "test_size": TEST_SIZE,
           "folds": N_FOLDS, "protected_not_used": PROTECTED}, "models": {}}  # fmt: skip
PREDS = {}

# %% [markdown]
# ## Models: logistic regression and LightGBM, all features and portable features

# %%
def logreg(cols, name):
    make = lambda: make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),  # noqa: E731
                                 LogisticRegression(max_iter=3000, C=0.5))  # fmt: skip
    oof = np.zeros(len(Xtr))
    for tr, va in folds:
        oof[va] = make().fit(Xtr.loc[tr, cols], ytr[tr]).predict_proba(Xtr.loc[va, cols])[:, 1]
    m = make().fit(Xtr[cols], ytr)
    p = m.predict_proba(Xte[cols])[:, 1]
    pd.Series(m[-1].coef_[0], index=cols).sort_values(key=np.abs, ascending=False).to_csv(
        f"{OUT}/{name}_coefficients.csv", header=["coef_standardized"])  # fmt: skip
    RESULTS["models"][name] = {"features": len(cols), "cv_oof": metrics(ytr, oof), "test": metrics(yte, p),
                               "test_auc_95ci": bootstrap_ci(yte, p)}  # fmt: skip
    PREDS[name] = p
    log(name, json.dumps(RESULTS["models"][name]["test"]))


PARAMS = {"objective": "binary", "metric": "auc", "learning_rate": 0.02, "num_leaves": 31,
          "min_child_samples": 50, "feature_fraction": 0.8, "bagging_fraction": 0.8, "bagging_freq": 1,
          "lambda_l2": 1.0, "verbose": -1, "seed": SEED, "num_threads": os.cpu_count()}  # fmt: skip


def lgbm(cols, name):
    oof, iters = np.zeros(len(Xtr)), []
    for tr, va in folds:
        m = lgb.train(PARAMS, lgb.Dataset(Xtr.loc[tr, cols], ytr[tr]), 5000,
                      valid_sets=[lgb.Dataset(Xtr.loc[va, cols], ytr[va])],
                      callbacks=[lgb.early_stopping(200, verbose=False)])  # fmt: skip
        oof[va] = m.predict(Xtr.loc[va, cols], num_iteration=m.best_iteration)
        iters.append(m.best_iteration)
    model = lgb.train(PARAMS, lgb.Dataset(Xtr[cols], ytr), int(np.mean(iters) * 1.1))
    iso = IsotonicRegression(out_of_bounds="clip", y_min=1e-4, y_max=1 - 1e-4).fit(oof, ytr)
    p = iso.predict(model.predict(Xte[cols]))
    contrib = model.predict(Xte[cols], pred_contrib=True)[:, :-1]
    pd.DataFrame({"feature": cols, "mean_abs_contribution": np.abs(contrib).mean(0),
                  "gain": model.feature_importance("gain")}).sort_values(
        "mean_abs_contribution", ascending=False).to_csv(f"{OUT}/{name}_feature_importance.csv", index=False)  # fmt: skip
    model.save_model(f"{OUT}/{name}.txt")
    json.dump({"x": iso.X_thresholds_.tolist(), "y": iso.y_thresholds_.tolist()}, open(f"{OUT}/{name}_calibrator.json", "w"))
    json.dump(cols, open(f"{OUT}/{name}_features.json", "w"))
    RESULTS["models"][name] = {"features": len(cols), "fold_best_iterations": iters, "cv_oof": metrics(ytr, oof),
                               "test": metrics(yte, p), "test_auc_95ci": bootstrap_ci(yte, p)}  # fmt: skip
    PREDS[name] = p
    log(name, json.dumps(RESULTS["models"][name]["test"]))


logreg(ALL, "logreg_all")
logreg(PORTABLE, "logreg_portable")
lgbm(ALL, "lgbm_all")
lgbm(PORTABLE, "lgbm_portable")

# %% [markdown]
# ## Fairness check (groups the model never saw)
# For each group: number of clients, observed default rate, mean predicted rate, AUC
# inside the group. Large gaps between predicted and observed rates in a group, or a much
# lower AUC, would mean the model treats that group worse.

# %%
groups = df.iloc[idx_te].reset_index(drop=True)
groups["age_band"] = pd.cut(groups["AGE"], [0, 25, 35, 45, 120], labels=["<=25", "26-35", "36-45", "46+"])
groups["sex"] = groups["SEX"].map({1: "male", 2: "female"})
fair = []
for model_name in ["lgbm_all", "lgbm_portable"]:
    p = PREDS[model_name]
    for attr in ["sex", "age_band", "MARRIAGE"]:
        for value, g in groups.groupby(attr, observed=True):
            i = g.index.to_numpy()
            if len(i) < 50 or yte[i].min() == yte[i].max():
                continue
            fair.append({"model": model_name, "attribute": attr, "group": str(value), "n": len(i),
                         "observed_rate": float(yte[i].mean()), "predicted_rate": float(p[i].mean()),
                         "auc": float(roc_auc_score(yte[i], p[i]))})  # fmt: skip
fair = pd.DataFrame(fair)
fair.to_csv(f"{OUT}/fairness.csv", index=False)
RESULTS["fairness"] = fair.to_dict(orient="records")
print(fair.to_string(index=False))

# %% [markdown]
# ## Report and outputs

# %%
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(6, 5))
for name, p in PREDS.items():
    fpr, tpr, _ = roc_curve(yte, p)
    ax.plot(fpr, tpr, label=f"{name} AUC={roc_auc_score(yte, p):.3f}")
ax.plot([0, 1], [0, 1], "k--", lw=0.8)
ax.set(title="ROC, holdout test (Taiwan)", xlabel="False positive rate", ylabel="True positive rate")
ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(f"{OUT}/roc.png", dpi=150)

RESULTS["runtime_s"] = round(time.time() - T0, 1)
json.dump(RESULTS, open(f"{OUT}/metrics.json", "w"), indent=1, default=str)
rows = [f"| {n} | {r['features']} | {r['test']['auc']:.3f} [{r['test_auc_95ci'][0]:.3f}, {r['test_auc_95ci'][1]:.3f}] | "
        f"{r['test']['pr_auc']:.3f} | {r['test']['ks']:.3f} | {r['test']['brier']:.4f} |" for n, r in RESULTS["models"].items()]  # fmt: skip
report = f"""# Taiwan credit default: results

- {checks['rows']:,} clients, default rate {checks['default_rate']:.2%}; 80/20 stratified split, seed {SEED}
- Sex, marital status and age are not used by any model (fairness table: `fairness.csv`)
- LightGBM probabilities calibrated with isotonic regression on out-of-fold predictions

| Model | Features | Test AUC [95% CI] | PR-AUC | KS | Brier |
|---|---|---|---|---|---|
{chr(10).join(rows)}

**Portable** = late months and share of each bill paid: what Alune computes from bill
payments in a wallet. Limits: Taiwan 2005 credit card holders, not Vietnamese students.
"""
Path(f"{OUT}/REPORT.md").write_text(report, encoding="utf-8")
print(report)
archive = shutil.make_archive("/kaggle/working/alune_taiwan_output", "zip", OUT)
print(archive, f"{os.path.getsize(archive) / 1e6:.1f} MB")
