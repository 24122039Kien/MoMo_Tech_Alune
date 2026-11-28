# %% [markdown]
# # Alune Scam Guard: classic text classifiers on Vietnamese SMS
#
# **Data:** [Vietnamese SMS scam dataset](https://github.com/trannguyenthaituan251209/vietnamese_sms_dataset)
# (2026, **CC BY 4.0**): 2,991 real messages, label 1 = spam/scam, 0 = legitimate; personal
# data already replaced by tokens such as `[PHONE]`, `[MONEY]`. Official split:
# `train.csv` 2,394 / `test.csv` 597.
#
# **Models:** keyword rules (baseline), Naive Bayes, logistic regression on character and
# word n-grams, linear SVM. 5-fold CV on train, then the untouched test set.
# The chosen model is exported for Scam Guard tier 2 together with the text
# normalization, so the app cleans messages exactly like the training data.
#
# **Run:** Settings → Internet **On**, Accelerator **None**. About 2–5 minutes.
# Output: `/kaggle/working/alune_scam_classic_output.zip`.

# %%
SEED = 42
N_FOLDS = 5
TARGET_RECALL = 0.95  # Scam Guard prefers a false alarm to a missed scam
BASE = "https://raw.githubusercontent.com/trannguyenthaituan251209/vietnamese_sms_dataset/main"
OUT = "/kaggle/working/output_scam_classic"

# %%
import json
import os
import platform
import re
import shutil
import sys
import time
import unicodedata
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


ENV = {"python": sys.version.split()[0], "platform": platform.platform()}
for name in ["numpy", "pandas", "sklearn", "joblib"]:
    ENV[name] = __import__(name).__version__
log("environment", json.dumps(ENV))

train = pd.read_csv(f"{BASE}/train.csv", encoding="utf-8-sig")
test = pd.read_csv(f"{BASE}/test.csv", encoding="utf-8-sig")
assert list(train.columns) == ["message", "label"] and list(test.columns) == ["message", "label"]
train, test = train.dropna(), test.dropna()
log("train", train.shape, "scam rate", round(train["label"].mean(), 3), "| test", test.shape,
    "scam rate", round(test["label"].mean(), 3))  # fmt: skip

# %% [markdown]
# ## Text normalization (exported for the app)
# The dataset already masks personal data, but some raw numbers and links remain. Alune
# receives raw messages, so the same rules run on both sides: links, phone numbers, money,
# account numbers and other digit runs become tokens.

# %%
RULES = [  # (pattern, replacement), applied in order, case-insensitive
    (r"https?://\S+|www\.\S+|\b[\w-]+\.(?:vn|com|net|org|xyz|top|cc|info|online|site|me|link|io|app)(?:/\S*)?",
     " [URL] "),
    (r"(?<!\d)(?:\+?84|0)(?:[\s.-]?\d){9,10}(?!\d)", " [PHONE] "),
    (r"\d+(?:[.,]\d+)*\s*(?:k|tr|triệu|trieu|nghìn|nghin|ngàn|ngan|đ|đồng|dong|vnd|vnđ)\b", " [MONEY] "),
    (r"(?<!\d)\d{9,}(?!\d)", " [BANK_ACC] "),
    (r"(?<!\d)\d{4,8}(?!\d)", " [NUMBER] "),
]  # fmt: skip
COMPILED = [(re.compile(p, re.IGNORECASE), r) for p, r in RULES]


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", str(text))
    for pattern, repl in COMPILED:
        text = pattern.sub(repl, text)
    return re.sub(r"\s+", " ", text).strip()


examples = ["Vay online duyệt 5 phút, chuyển phí hồ sơ 500k vào STK 0123456789 để giải ngân",
            "Ma OTP xac thuc GD la 066595", "Truy cập https://abc.xyz/nhan-qua ngay, gọi 0912 345 678"]  # fmt: skip
for e in examples:
    log("normalize:", e, "->", normalize(e))
train["text"], test["text"] = train["message"].map(normalize), test["message"].map(normalize)

# %% [markdown]
# ## Leakage check: duplicates between train and test

# %%
def key(t: str) -> str:
    return re.sub(r"\W+", " ", t.lower()).strip()


def shingles(t: str, n: int = 5) -> set:
    t = key(t)
    return {t[i:i + n] for i in range(max(1, len(t) - n + 1))}


train_keys = set(train["text"].map(key))
exact = test["text"].map(key).isin(train_keys)
tr_sh = [shingles(t) for t in train["text"]]
near = []
for t in test["text"]:
    s = shingles(t)
    near.append(max((len(s & u) / len(s | u) for u in tr_sh), default=0) >= 0.85)
near = np.array(near)
leak = {"test_exact_duplicates_of_train": int(exact.sum()),
        "test_near_duplicates_jaccard_0.85": int(near.sum()), "test_size": len(test)}  # fmt: skip
log("leakage", json.dumps(leak))
test_clean = test[~near].reset_index(drop=True)  # near includes exact duplicates
log("clean test (near-duplicates removed)", len(test_clean))

# %% [markdown]
# ## Models

# %%
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)  # fmt: skip
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import FeatureUnion, make_pipeline
from sklearn.svm import LinearSVC

KEYWORDS = r"phí hồ sơ|phi ho so|giải ngân|giai ngan|otp|mã xác thực|duyệt\s*\d+\s*phút|việc nhẹ lương cao|" \
           r"hoa hồng|làm nhiệm vụ|trúng thưởng|trung thuong|nhận quà|khóa tài khoản|khoa tai khoan|" \
           r"công an|tòa án|cập nhật thông tin|xác minh|\[url\]|vay nhanh|vay online|lãi suất 0"  # fmt: skip


def char_word():
    return FeatureUnion([
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True, max_features=200_000)),
        ("word", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=2, sublinear_tf=True, token_pattern=r"(?u)\[?\b\w+\b\]?")),
    ])  # fmt: skip


MODELS = {
    "naive_bayes_word": lambda: make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=2), MultinomialNB(alpha=0.1)),
    "logreg_char_word": lambda: make_pipeline(char_word(), LogisticRegression(C=8, max_iter=4000, class_weight="balanced")),
    "linear_svm_char_word": lambda: make_pipeline(char_word(), CalibratedClassifierCV(LinearSVC(C=0.5, class_weight="balanced"), cv=3)),
}  # fmt: skip

Xtr, ytr = train["text"], train["label"].to_numpy()
cv = StratifiedKFold(N_FOLDS, shuffle=True, random_state=SEED)


def scores(y, p, threshold):
    pred = (p >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {"threshold": float(threshold), "precision": float(precision_score(y, pred, zero_division=0)),
            "recall": float(recall_score(y, pred)), "f1": float(f1_score(y, pred)),
            "false_positive_rate": float(fp / max(fp + tn, 1)), "tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn)}  # fmt: skip


def threshold_for_recall(y, p, target):
    best = 0.5
    for t in np.unique(np.round(p, 4))[::-1]:
        if recall_score(y, (p >= t).astype(int)) >= target:
            best = float(t)
            break
    return best


RESULTS = {"environment": ENV, "data": {"train": len(train), "test": len(test), "test_clean": len(test_clean),
           "train_scam_rate": float(ytr.mean())}, "leakage": leak, "normalization_rules": RULES, "models": {}}  # fmt: skip

kw = re.compile(KEYWORDS, re.IGNORECASE)
for split, frame in [("test", test), ("test_clean", test_clean)]:
    pred = frame["text"].map(lambda t: int(bool(kw.search(t)))).to_numpy()
    RESULTS["models"].setdefault("keyword_rules", {})[split] = scores(frame["label"].to_numpy(), pred, 0.5)
log("keyword_rules", json.dumps(RESULTS["models"]["keyword_rules"]["test_clean"]))

fitted = {}
for name, make in MODELS.items():
    t = time.time()
    oof = cross_val_predict(make(), Xtr, ytr, cv=cv, method="predict_proba")[:, 1]
    thr = threshold_for_recall(ytr, oof, TARGET_RECALL)
    model = make().fit(Xtr, ytr)
    fitted[name] = model
    res = {"cv_oof": {"roc_auc": float(roc_auc_score(ytr, oof)), "pr_auc": float(average_precision_score(ytr, oof)),
                      "at_0.5": scores(ytr, oof, 0.5), "at_recall_target": scores(ytr, oof, thr)},
           "fit_seconds": round(time.time() - t, 1)}  # fmt: skip
    for split, frame in [("test", test), ("test_clean", test_clean)]:
        y, p = frame["label"].to_numpy(), model.predict_proba(frame["text"])[:, 1]
        res[split] = {"roc_auc": float(roc_auc_score(y, p)), "pr_auc": float(average_precision_score(y, p)),
                      "at_0.5": scores(y, p, 0.5), "at_recall_target": scores(y, p, thr)}  # fmt: skip
    msgs = list(test["text"].iloc[:300])
    t = time.perf_counter()
    for m in msgs:
        model.predict_proba([m])
    res["latency_ms_per_message"] = round((time.perf_counter() - t) / len(msgs) * 1000, 3)
    RESULTS["models"][name] = res
    log(name, "clean test F1@0.5", round(res["test_clean"]["at_0.5"]["f1"], 4),
        "recall@target", round(res["test_clean"]["at_recall_target"]["recall"], 4), f"{res['latency_ms_per_message']} ms")  # fmt: skip

# %% [markdown]
# ## Choose, export, error analysis

# %%
import joblib

best = max((n for n in MODELS), key=lambda n: RESULTS["models"][n]["cv_oof"]["pr_auc"])  # chosen on CV, not on test
thr = RESULTS["models"][best]["cv_oof"]["at_recall_target"]["threshold"]
joblib.dump(fitted[best], f"{OUT}/scam_classifier.joblib")
json.dump({"model": best, "threshold_high_recall": thr, "threshold_default": 0.5, "target_recall": TARGET_RECALL,
           "normalization_rules": RULES, "sklearn_version": ENV["sklearn"],
           "label": {"1": "spam_or_scam", "0": "legitimate"}}, open(f"{OUT}/scam_classifier_config.json", "w"),
          ensure_ascii=False, indent=1)  # fmt: skip
RESULTS["chosen"] = {"model": best, "threshold": thr, "chosen_by": "CV PR-AUC"}

p = fitted[best].predict_proba(test_clean["text"])[:, 1]
errors = test_clean.assign(prob=p, pred=(p >= thr).astype(int))
errors[errors["pred"] != errors["label"]].sort_values("prob").to_csv(f"{OUT}/errors_{best}.csv", index=False)
pd.DataFrame({"message": test["message"], "label": test["label"],
              **{n: m.predict_proba(test["text"])[:, 1] for n, m in fitted.items()}}).to_csv(
    f"{OUT}/test_predictions.csv", index=False)  # fmt: skip

RESULTS["runtime_s"] = round(time.time() - T0, 1)
json.dump(RESULTS, open(f"{OUT}/metrics.json", "w"), ensure_ascii=False, indent=1, default=str)
rows = []
for n, r in RESULTS["models"].items():
    c = r["test_clean"]
    if n == "keyword_rules":
        rows.append(f"| {n} | – | {c['precision']:.3f} | {c['recall']:.3f} | {c['f1']:.3f} | – | – |")
    else:
        a, h = c["at_0.5"], c["at_recall_target"]
        rows.append(f"| {n} | {c['pr_auc']:.3f} | {a['precision']:.3f} | {a['recall']:.3f} | {a['f1']:.3f} | "
                    f"{h['precision']:.3f} / {h['recall']:.3f} | {r['latency_ms_per_message']} |")  # fmt: skip
report = f"""# Scam SMS, classic models: results

- Train {len(train):,} / test {len(test):,}; test without near-duplicates of train: {len(test_clean):,}
  (exact duplicates {leak['test_exact_duplicates_of_train']}, near-duplicates {leak['test_near_duplicates_jaccard_0.85']})
- Label 1 = spam or scam (the dataset does not separate them)
- Threshold "high recall" chosen on CV to reach recall ≥ {TARGET_RECALL:.0%}, then applied to test

| Model (clean test) | PR-AUC | Precision@0.5 | Recall@0.5 | F1@0.5 | P / R @ high-recall threshold | ms / message |
|---|---|---|---|---|---|---|
{chr(10).join(rows)}

Chosen for Scam Guard tier 2: **{best}** (best CV PR-AUC), threshold {thr:.3f}.
Exported: `scam_classifier.joblib` (needs scikit-learn {ENV['sklearn']}) + `scam_classifier_config.json`
(threshold, normalization rules to apply to raw messages in the app).
"""
Path(f"{OUT}/REPORT.md").write_text(report, encoding="utf-8")
print(report)
archive = shutil.make_archive("/kaggle/working/alune_scam_classic_output", "zip", OUT)
print(archive, f"{os.path.getsize(archive) / 1e6:.1f} MB")
