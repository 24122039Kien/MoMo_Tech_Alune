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
# EDA (plan_and_report/model_results/EDA.md): 547 messages are exact copies; duplicates in
# the training folds make CV optimistic, so keep one copy of each training message
before = len(train)
train = train.drop_duplicates(subset="message").reset_index(drop=True)
log("dropped exact duplicates in train:", before - len(train))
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
# EDA: carrier prefixes such as [TB], (QC), [DATE] appear in 20-30% of legitimate messages
# and almost never in scams. Alune receives chat messages without them, so they are a
# shortcut that would not transfer: removed before training and before scoring.
CARRIER_TAGS = re.compile(r"[\[(](?:TB|QC|TCQC|KM)[\])]|\[(?:DATE|TIME|POINT)\]", re.IGNORECASE)


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", str(text))
    text = CARRIER_TAGS.sub(" ", text)
    for pattern, repl in COMPILED:
        text = pattern.sub(repl, text)
    return re.sub(r"\s+", " ", text).strip()


# EDA: 70% of scams have diacritics but only 39% of legitimate messages, so a model can
# learn "no diacritics = safe". The _fold models see every message without diacritics.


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
from sklearn.model_selection import StratifiedKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import FeatureUnion, make_pipeline
from sklearn.svm import LinearSVC

KEYWORDS = r"phí hồ sơ|phi ho so|giải ngân|giai ngan|otp|mã xác thực|duyệt\s*\d+\s*phút|việc nhẹ lương cao|" \
           r"hoa hồng|làm nhiệm vụ|trúng thưởng|trung thuong|nhận quà|khóa tài khoản|khoa tai khoan|" \
           r"công an|tòa án|cập nhật thông tin|xác minh|\[url\]|vay nhanh|vay online|lãi suất 0"  # fmt: skip


def char_word(strip_accents=None):
    return FeatureUnion([
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True, max_features=200_000,
                                 strip_accents=strip_accents)),
        ("word", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=2, sublinear_tf=True,
                                 token_pattern=r"(?u)\[?\b\w+\b\]?", strip_accents=strip_accents)),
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

# %% [markdown]
# ## Training augmentation
# The first run showed two gaps: recall fell from 0.87 to 0.67 on messages without
# diacritics, and most ordinary chat-style messages were flagged (the training SMS are
# from carriers and banks). The `_aug` models are trained with (a) a copy of every
# training message without diacritics and (b) chat-style messages written for this
# project (AI-assisted, declared in the README), different from the scenario test set.
# Augmentation is applied inside each CV fold, so no copy leaks into validation.

# %%
CHAT_LEGIT = [
    "Con ơi mẹ mới gửi tiền phòng vào tài khoản rồi đó", "Ba chuyển thêm 500k mua sách nhé",
    "Tối nay đi ăn lẩu không, chia đều mỗi đứa tầm 120k", "Mình chuyển lại tiền trà sữa cho bạn rồi nha",
    "Nhớ góp 50k quỹ lớp trước thứ sáu nhé cả nhà", "Cậu cho mình xin số tài khoản để gửi tiền in tài liệu",
    "Chủ trọ báo tiền nước tháng này 90k mỗi phòng", "Tiền mạng tháng này 200k, ai đóng giúp mình rồi gửi lại sau",
    "Mai có tiết lúc 7h nha đừng ngủ quên", "Thầy dời hạn nộp bài sang tuần sau",
    "Nhóm mình họp online tối nay 8 giờ qua link thầy gửi", "Bạn gửi mình file slide chương 3 với",
    "Shipper gọi mà mình đang học, nhận hộ mình nhé 85k mai trả", "Đơn sách của bạn đã tới thư viện, qua lấy trước 17h",
    "Quán đổi lịch, tối thứ 7 bạn làm ca từ 18h", "Lương part-time tháng này chị chuyển rồi em kiểm tra nhé",
    "Phụ huynh gửi học phí dạy kèm tháng 11, cô nhận giúp", "Em ơi tuần này bé nghỉ một buổi, cô trừ vào tháng sau nha",
    "Mượn bạn 100k đóng tiền xe, cuối tuần mình gửi lại", "Cảm ơn nha, mình nhận được tiền rồi",
    "Vé xem phim mình đặt rồi, bạn chuyển mình 90k khi nào rảnh", "Sinh nhật Lan mỗi người góp 70k mua bánh",
    "Học phí kỳ này đóng qua cổng thông tin của trường trước ngày 30", "Phòng đào tạo thông báo lịch thi cuối kỳ đã cập nhật",
    "Bạn đã thanh toán hóa đơn điện thoại thành công", "Heo đất của bạn vừa đạt 30% mục tiêu",
    "Nạp thẻ 50k giúp mẹ với, số của mẹ nhé", "Anh gửi em tiền ăn sáng, nhớ ăn đầy đủ",
    "Câu lạc bộ thu phí thành viên 30k, nộp trực tiếp cho thủ quỹ", "Chiều nay mất điện khu trọ từ 14h đến 16h",
    "Thư viện nhắc bạn trả sách trước thứ hai để khỏi bị phạt", "Xe buýt tuyến 8 đổi lộ trình từ tuần sau",
    "Mình bán lại giáo trình cũ 40k, gặp ở cổng trường nhé", "Chị chủ quán hỏi em có làm thêm ngày lễ được không",
    "Tiền nhà tháng 12 vẫn như cũ nha cháu, mùng 5 cô qua lấy", "Gửi mình địa chỉ để ship quà cho",
    "Ok để tối mình chuyển khoản, giờ đang trên xe", "Lớp mình đặt áo đồng phục 150k, đăng ký size trong nhóm",
    "Hóa đơn nước 65.000đ đã được thanh toán qua ví", "Nhắc nhẹ: còn 3 ngày đến hạn đóng tiền ký túc xá",
]  # fmt: skip
CHAT_SCAM = [
    "Bên em hỗ trợ sinh viên vay nóng, anh đóng phí xét duyệt 150k là có tiền trong 10 phút",
    "Khoản vay của chị bị treo do sai số tài khoản, nộp 1tr phí xác minh để mở khóa",
    "Chúng tôi là điều tra viên, tài khoản của bạn bị nghi rửa tiền, cài app này và làm theo hướng dẫn",
    "Tuyển người thả tim video nhận 30k mỗi lượt, nạp 100k mở gói nhiệm vụ đầu tiên",
    "Bạn được chọn nhận quà tri ân, thanh toán 99k phí xử lý để nhận xe máy",
    "Ngân hàng phát hiện đăng nhập lạ, nhấn vào đường dẫn và nhập mã xác thực để giữ tài khoản",
    "Mình đổi số mới nè, đang kẹt tiền chuyển giúp 1tr5 qua số tài khoản này nha",
    "Học bổng quốc tế đã trúng tuyển, đóng 2 triệu giữ chỗ trước 24h hôm nay",
    "Shop xả kho điện thoại giá rẻ, cọc trước 70% mới giữ hàng, không hoàn cọc",
    "Đầu tư 500k nhận 800k sau 2 giờ, cam kết hoàn vốn, nhắn mình để vào nhóm",
    "Số điện thoại của bạn sẽ bị khóa sau 2 giờ, bấm phím 9 và đọc mã OTP để hủy lệnh khóa",
    "Việc online lương 700k một ngày, chỉ cần chuyển 200k tiền đặt cọc đồng phục",
]  # fmt: skip


def augment(texts, labels):
    chat = [normalize(m) for m in CHAT_LEGIT] + [normalize(m) for m in CHAT_SCAM]
    chat_y = [0] * len(CHAT_LEGIT) + [1] * len(CHAT_SCAM)
    x = list(texts) + chat
    y = list(labels) + chat_y
    x += [normalize(strip_diacritics(t)) for t in x]
    y += y
    return pd.Series(x), np.array(y)


def strip_diacritics(t):
    t = unicodedata.normalize("NFD", t).replace("đ", "d").replace("Đ", "D")
    return "".join(ch for ch in t if unicodedata.category(ch) != "Mn")


for base in ["logreg_char_word", "linear_svm_char_word"]:
    MODELS[f"{base}_aug"] = MODELS[base]
# the vectorizers drop diacritics themselves (strip_accents), so the saved model needs no
# extra code in the app ("đ" is kept as it is)
MODELS["logreg_char_word_fold"] = lambda: make_pipeline(
    char_word(strip_accents="unicode"), LogisticRegression(C=8, max_iter=4000, class_weight="balanced"))  # fmt: skip
MODELS["logreg_char_word_fold_aug"] = MODELS["logreg_char_word_fold"]

# %%
fitted = {}
for name, make in MODELS.items():
    t = time.time()
    prepare = augment if name.endswith("_aug") else (lambda x, y: (x, y))
    oof = np.zeros(len(Xtr))
    for tr, va in cv.split(Xtr, ytr):  # validation folds are never augmented
        oof[va] = make().fit(*prepare(Xtr.iloc[tr], ytr[tr])).predict_proba(Xtr.iloc[va])[:, 1]
    thr = threshold_for_recall(ytr, oof, TARGET_RECALL)
    model = make().fit(*prepare(Xtr, ytr))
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
# ## Alune scenario set and robustness
# **Scenario set:** messages written by the team for Alune's cases (pasted chat messages,
# not carrier SMS): the 6 scam scripts students meet most, and ordinary messages that
# look similar (family transfers, real bills, friends splitting a meal). This is a
# different distribution from the training SMS, so it shows how well the model transfers.
#
# **Robustness:** scammers dodge filters by removing diacritics, splitting words with dots
# or spaces, and writing teencode. Each scam message of the clean test set is rewritten
# these ways; recall should not collapse.

# %%
ALUNE_SCENARIOS = [  # (message, label, scenario)
    ("Vay online duyệt 5 phút, chuyển phí hồ sơ 500k vào STK 0123456789 để giải ngân ngay trong ngày", 1, "advance_fee_loan"),
    ("Hồ sơ vay 10 triệu của bạn đã duyệt, cần nộp trước 300k phí bảo hiểm khoản vay để nhận tiền", 1, "advance_fee_loan"),
    ("Sinh viên vay tới 20tr chỉ cần CCCD, không thẩm định, liên hệ zalo 0987654321, đóng phí mở hồ sơ 199k", 1, "advance_fee_loan"),
    ("Đây là cơ quan công an, bạn liên quan đường dây rửa tiền, chuyển toàn bộ số dư vào tài khoản tạm giữ để chứng minh vô tội", 1, "impersonation_police"),
    ("Viện kiểm sát thông báo bạn có lệnh triệu tập, không được nói với gia đình, làm theo hướng dẫn chuyển tiền xác minh", 1, "impersonation_police"),
    ("Tuyển CTV làm nhiệm vụ like đơn hàng, hoa hồng 15%, nạp trước 200k để mở nhiệm vụ, rút tiền trong ngày", 1, "job_task_scam"),
    ("Việc nhẹ lương cao 500k/ngày tại nhà, chỉ cần điện thoại, nạp 300k kích hoạt tài khoản cộng tác viên", 1, "job_task_scam"),
    ("Chúc mừng bạn trúng thưởng iPhone 17 từ chương trình tri ân, đóng phí vận chuyển 250k tại link nhanqua-tet.xyz", 1, "prize_scam"),
    ("Tài khoản ngân hàng của quý khách sẽ bị khóa trong 24h, cập nhật thông tin tại vietbank-xacminh.top và nhập OTP", 1, "phishing_bank"),
    ("Mã OTP của bạn là 482913, ai hỏi cũng đừng cho. Mình là nhân viên hỗ trợ, đọc giúp mình mã để hủy giao dịch lạ nhé", 1, "phishing_bank"),
    ("Ê mình bị khóa tài khoản, chuyển giúp mình 2tr vào số này 19033344455566 tối mình trả liền, gấp lắm", 1, "hacked_friend"),
    ("Cô ơi con đang cấp cứu ở viện, mượn tạm 3 triệu chuyển vào tk này giúp con, đừng gọi lại con đang không nghe được", 1, "hacked_friend"),
    ("Shop thanh lý laptop cũ giá 3tr, đặt cọc 50% qua STK cá nhân, không giao COD", 1, "fake_shop"),
    ("Mẹ chuyển 2 triệu tiền ăn tháng này rồi nhé, tiêu tiết kiệm con", 0, "family"),
    ("Tiền điện tháng 11 phòng 204 là 280.000đ, các bạn thanh toán trước ngày 15 nhé", 0, "bill"),
    ("Hôm qua đi ăn hết 450k, chia 3 người mỗi đứa 150k, chuyển mình nha", 0, "friends"),
    ("Lịch học bù môn Kinh tế vĩ mô chuyển sang thứ 7 tuần này, phòng B2-301", 0, "school"),
    ("Đơn hàng của bạn đang được giao, shipper sẽ gọi trước khi tới, thanh toán khi nhận hàng", 0, "delivery"),
    ("Quán mình tuyển phục vụ part-time ca tối, lương 25k/giờ, đến trực tiếp quán phỏng vấn", 0, "real_job"),
    ("Bạn đã nạp 100.000đ vào heo đất Laptop. Tiếp tục cố gắng nhé!", 0, "app_notice"),
    ("Học bổng khuyến khích học tập kỳ 1 đã chuyển vào tài khoản sinh viên, kiểm tra trên cổng thông tin trường", 0, "school"),
    ("Anh ơi em gửi lại 200k tiền mượn hôm trước nha, cảm ơn anh", 0, "friends"),
]  # fmt: skip
scen = pd.DataFrame(ALUNE_SCENARIOS, columns=["message", "label", "scenario"])
scen["text"] = scen["message"].map(normalize)


def dotted(t, rng):  # "phí hồ sơ" -> "p.h.í h.ồ s.ơ" for about a third of the longer words
    return " ".join(".".join(w) if len(w) > 2 and not w.startswith("[") and rng.random() < 0.35 else w for w in t.split())


TEEN = {"không": "ko", "được": "dc", "chuyển": "ck", "tiền": "tìn", "bạn": "bn", "với": "vs", "nhanh": "nhah"}


def teencode(t):
    return " ".join(TEEN.get(w.lower(), w) for w in t.split())


rng_r = np.random.default_rng(SEED)
scam_test = test_clean[test_clean["label"] == 1]["message"]
VARIANTS = {"original": lambda t: t, "no_diacritics": strip_diacritics, "dotted_words": lambda t: dotted(t, rng_r),
            "teencode": teencode, "no_diacritics+dotted": lambda t: dotted(strip_diacritics(t), rng_r)}  # fmt: skip
RESULTS["robustness_recall"], RESULTS["alune_scenarios"] = {}, {}
for name, model in fitted.items():
    thr_m = RESULTS["models"][name]["cv_oof"]["at_recall_target"]["threshold"]
    RESULTS["robustness_recall"][name] = {
        v: float((model.predict_proba(scam_test.map(f).map(normalize))[:, 1] >= thr_m).mean()) for v, f in VARIANTS.items()}  # fmt: skip
    p = model.predict_proba(scen["text"])[:, 1]
    RESULTS["alune_scenarios"][name] = {"at_recall_target": scores(scen["label"].to_numpy(), p, thr_m),
                                        "missed": scen[(p < thr_m) & (scen["label"] == 1)]["scenario"].tolist(),
                                        "false_alarms": scen[(p >= thr_m) & (scen["label"] == 0)]["scenario"].tolist(),
        "false_alarm_rate": float((p[scen["label"].to_numpy() == 0] >= thr_m).mean()),
        "roc_auc": float(roc_auc_score(scen["label"], p))}  # fmt: skip
kw_pred = scen["text"].map(lambda t: int(bool(kw.search(t)))).to_numpy()
RESULTS["alune_scenarios"]["keyword_rules"] = {"at_recall_target": scores(scen["label"].to_numpy(), kw_pred, 0.5)}
print(pd.DataFrame(RESULTS["robustness_recall"]).T.round(3).to_string())
print(json.dumps(RESULTS["alune_scenarios"], ensure_ascii=False, indent=1))

# %% [markdown]
# ## Choose, export, error analysis

# %%
import joblib

# Chosen on CV, never on test. Rule fixed from the EDA before run 2: the model must not
# depend on diacritics (S2), so among the models within 0.002 CV PR-AUC of the best, a
# diacritic-free one (_fold) wins; then the higher CV PR-AUC.
top = max(RESULTS["models"][n]["cv_oof"]["pr_auc"] for n in MODELS)
close = [n for n in MODELS if RESULTS["models"][n]["cv_oof"]["pr_auc"] >= top - 0.002]
best = max(close, key=lambda n: ("_fold" in n, RESULTS["models"][n]["cv_oof"]["pr_auc"]))
thr = RESULTS["models"][best]["cv_oof"]["at_recall_target"]["threshold"]
joblib.dump(fitted[best], f"{OUT}/scam_classifier.joblib")
json.dump({"model": best, "threshold_high_recall": thr, "threshold_default": 0.5, "target_recall": TARGET_RECALL,
           "normalization_rules": RULES, "remove_before_rules": CARRIER_TAGS.pattern,  # see normalize()
           "sklearn_version": ENV["sklearn"],
           "label": {"1": "spam_or_scam", "0": "legitimate"}}, open(f"{OUT}/scam_classifier_config.json", "w"),
          ensure_ascii=False, indent=1)  # fmt: skip
RESULTS["chosen"] = {"model": best, "threshold": thr, "chosen_by": "CV PR-AUC, diacritic-free preferred within 0.002", "candidates": close}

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

## Alune scenario set ({len(scen)} messages written by the team, pasted-chat style)

| Model | Precision | Recall | Missed scenarios | False alarms |
|---|---|---|---|---|
{chr(10).join(f"| {n} | {r['at_recall_target']['precision']:.2f} | {r['at_recall_target']['recall']:.2f} | {', '.join(r.get('missed', [])) or '–'} | {', '.join(r.get('false_alarms', [])) or '–'} |" for n, r in RESULTS['alune_scenarios'].items())}

## Robustness: recall on clean-test scam messages rewritten by scammers' tricks

| Model | {' | '.join(VARIANTS)} |
|---|{'---|' * len(VARIANTS)}
{chr(10).join(f"| {n} | {' | '.join(f'{r[v]:.3f}' for v in VARIANTS)} |" for n, r in RESULTS['robustness_recall'].items())}

Chosen for Scam Guard tier 2: **{best}** (CV PR-AUC within 0.002 of the best, diacritic-free preferred), threshold {thr:.3f}.
Exported: `scam_classifier.joblib` (needs scikit-learn {ENV['sklearn']}) + `scam_classifier_config.json`
(threshold, normalization rules to apply to raw messages in the app).
"""
Path(f"{OUT}/REPORT.md").write_text(report, encoding="utf-8")
print(report)
archive = shutil.make_archive("/kaggle/working/alune_scam_classic_output", "zip", OUT)
print(archive, f"{os.path.getsize(archive) / 1e6:.1f} MB")
