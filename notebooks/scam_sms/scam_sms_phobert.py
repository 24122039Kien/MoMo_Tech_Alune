# %% [markdown]
# # Alune Scam Guard: PhoBERT fine-tuning and int8 quantization
#
# Same data and split as `scam_sms_classic` (Vietnamese SMS, CC BY 4.0). Fine-tunes
# [vinai/phobert-base-v2](https://huggingface.co/vinai/phobert-base-v2), then measures on
# CPU what quantization to int8 costs in F1 and saves in size and latency: this decides
# whether PhoBERT can run inside Alune's small server or stays a slide-only experiment.
#
# **Run:** Settings → Accelerator **GPU T4 x2** (one GPU is enough), Internet **On**.
# About 15–25 minutes. Output: `/kaggle/working/alune_scam_phobert_output.zip`
# (metrics and predictions; the fine-tuned model is in `/kaggle/working/phobert_model`,
# about 540 MB, download it only if the app will use it).
#
# PhoBERT was pre-trained on word-segmented text, so messages are segmented with pyvi
# (falls back to raw syllables if pyvi cannot be installed; the report states which).

# %%
SEED = 42
MODEL = "vinai/phobert-base-v2"
MAX_LEN = 128
EPOCHS = 4
BATCH = 32
LR = 2e-5
TARGET_RECALL = 0.95
SEEDS = [42, 43, 44]  # small data: report mean ± std over seeds
SEGMENT = True  # word-segment with pyvi like PhoBERT's pre-training (falls back to raw text)
BASE = "https://raw.githubusercontent.com/trannguyenthaituan251209/vietnamese_sms_dataset/main"
OUT = "/kaggle/working/output_scam_phobert"
MODEL_DIR = "/kaggle/working/phobert_model"

# %%
import json
import os
import re
import shutil
import time
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import average_precision_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

os.makedirs(OUT, exist_ok=True)
T0 = time.time()
torch.manual_seed(SEED)
np.random.seed(SEED)


def log(*parts):
    line = f"[{time.time() - T0:7.1f}s] " + " ".join(str(p) for p in parts)
    print(line, flush=True)
    with open(f"{OUT}/run_log.txt", "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


import transformers

GPUS = torch.cuda.device_count()
ENV = {"torch": torch.__version__, "transformers": transformers.__version__, "gpus": GPUS,
       "gpu_names": [torch.cuda.get_device_name(i) for i in range(GPUS)]}  # fmt: skip
log("environment", json.dumps(ENV))
assert GPUS > 0, "Turn on a GPU accelerator"
dev = torch.device("cuda")

# %% [markdown]
# ## Data (same normalization as the classic notebook, without lowercasing)

# %%
RULES = [
    (r"https?://\S+|www\.\S+|\b[\w-]+\.(?:vn|com|net|org|xyz|top|cc|info|online|site|me|link|io|app)(?:/\S*)?",
     " [URL] "),
    (r"(?<!\d)(?:\+?84|0)(?:[\s.-]?\d){9,10}(?!\d)", " [PHONE] "),
    (r"\d+(?:[.,]\d+)*\s*(?:k|tr|triệu|trieu|nghìn|nghin|ngàn|ngan|đ|đồng|dong|vnd|vnđ)\b", " [MONEY] "),
    (r"(?<!\d)\d{9,}(?!\d)", " [BANK_ACC] "),
    (r"(?<!\d)\d{4,8}(?!\d)", " [NUMBER] "),
]  # fmt: skip
COMPILED = [(re.compile(p, re.IGNORECASE), r) for p, r in RULES]


def normalize(text):
    text = unicodedata.normalize("NFC", str(text))
    for pattern, repl in COMPILED:
        text = pattern.sub(repl, text)
    return re.sub(r"\s+", " ", text).strip()


segment = None
if SEGMENT:
    try:
        from pyvi import ViTokenizer
    except ImportError:
        os.system("pip install -q pyvi")
        try:
            from pyvi import ViTokenizer
        except ImportError:
            ViTokenizer = None
    if ViTokenizer is not None:
        segment = ViTokenizer.tokenize
log("word segmentation", "pyvi" if segment else "off (raw syllables)")


def prepare(text):
    t = normalize(text)
    return segment(t) if segment else t


train = pd.read_csv(f"{BASE}/train.csv", encoding="utf-8-sig").dropna()
test = pd.read_csv(f"{BASE}/test.csv", encoding="utf-8-sig").dropna().reset_index(drop=True)
train["text"], test["text"] = train["message"].map(prepare), test["message"].map(prepare)


def key(t):
    return re.sub(r"\W+", " ", normalize(t).lower()).strip()


def shingles(t, n=5):
    t = key(t)
    return {t[i:i + n] for i in range(max(1, len(t) - n + 1))}


# same near-duplicate filter as the classic notebook, so both report the same clean test
tr_sh = [shingles(t) for t in train["message"]]
near = np.array([max((len(s & u) / len(s | u) for u in tr_sh), default=0) >= 0.85
                 for s in (shingles(t) for t in test["message"])])  # fmt: skip
test_clean = test[~near].reset_index(drop=True)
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
scen["text"] = scen["message"].map(prepare)
fit, val = train_test_split(train, test_size=0.1, random_state=SEED, stratify=train["label"])
log("fit", len(fit), "val", len(val), "test", len(test), "test_clean", len(test_clean), "scenarios", len(scen))

tok = AutoTokenizer.from_pretrained(MODEL)


def encode(frame):
    enc = tok(list(frame["text"]), truncation=True, max_length=MAX_LEN, padding="max_length", return_tensors="pt")
    return torch.utils.data.TensorDataset(enc["input_ids"], enc["attention_mask"],
                                          torch.tensor(frame["label"].to_numpy(), dtype=torch.long))  # fmt: skip


ds = {"fit": encode(fit), "val": encode(val), "test": encode(test), "test_clean": encode(test_clean),
      "scen": encode(scen)}
lengths = [len(tok(t)["input_ids"]) for t in test["text"]]
log("tokens per test message: median", int(np.median(lengths)), "share truncated", round(np.mean(np.array(lengths) > MAX_LEN), 3))

# %% [markdown]
# ## Fine-tune, once per seed (both GPUs with DataParallel when available)

# %%
def predict(m, dataset, device, batch=64):
    m.eval()
    probs = []
    with torch.no_grad():
        for ids, mask, _ in torch.utils.data.DataLoader(dataset, batch_size=batch):
            with torch.autocast(device.type, dtype=torch.float16, enabled=device.type == "cuda"):
                logits = m(input_ids=ids.to(device), attention_mask=mask.to(device)).logits
            probs.append(torch.softmax(logits.float(), -1)[:, 1].cpu().numpy())
    return np.concatenate(probs)


def scores(y, p, thr):
    pred = (p >= thr).astype(int)
    return {"threshold": float(thr), "precision": float(precision_score(y, pred, zero_division=0)),
            "recall": float(recall_score(y, pred)), "f1": float(f1_score(y, pred))}  # fmt: skip


def threshold_for_recall(y, p, target):
    for t in np.unique(np.round(p, 4))[::-1]:
        if recall_score(y, (p >= t).astype(int)) >= target:
            return float(t)
    return 0.5


def train_once(seed):
    torch.manual_seed(seed)
    np.random.seed(seed)
    out_dir = f"{MODEL_DIR}/seed{seed}"
    model = AutoModelForSequenceClassification.from_pretrained(MODEL, num_labels=2).to(dev)
    net = torch.nn.DataParallel(model) if GPUS > 1 else model
    gen = torch.Generator().manual_seed(seed)
    loader = torch.utils.data.DataLoader(ds["fit"], batch_size=BATCH, shuffle=True, generator=gen)
    opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
    steps = EPOCHS * len(loader)
    sched = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps)
    scaler = torch.cuda.amp.GradScaler()
    best_f1, history = -1, []
    for epoch in range(EPOCHS):
        net.train()
        total = 0
        for ids, mask, y in loader:
            opt.zero_grad(set_to_none=True)
            with torch.autocast("cuda", dtype=torch.float16):
                loss = net(input_ids=ids.to(dev), attention_mask=mask.to(dev), labels=y.to(dev)).loss.mean()
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(opt)
            scaler.update()
            sched.step()
            total += loss.item() * len(y)
        pv = predict(model, ds["val"], dev)
        f1 = f1_score(val["label"], (pv >= 0.5).astype(int))
        history.append({"epoch": epoch + 1, "train_loss": total / len(fit), "val_f1": float(f1),
                        "val_pr_auc": float(average_precision_score(val["label"], pv))})  # fmt: skip
        log(f"seed {seed}", json.dumps(history[-1]))
        if f1 > best_f1:
            best_f1 = f1
            model.save_pretrained(out_dir)
            tok.save_pretrained(out_dir)
    best = AutoModelForSequenceClassification.from_pretrained(out_dir).to(dev)
    pv = predict(best, ds["val"], dev)
    thr = threshold_for_recall(val["label"].to_numpy(), pv, TARGET_RECALL)  # chosen on validation
    res = {"seed": seed, "best_val_f1": float(best_f1), "threshold_high_recall": thr, "history": history}
    preds = {}
    for split, frame in [("test", test), ("test_clean", test_clean), ("scen", scen)]:
        y, p = frame["label"].to_numpy(), predict(best, ds[split], dev)
        preds[split] = p
        res[split] = {"roc_auc": float(roc_auc_score(y, p)), "pr_auc": float(average_precision_score(y, p)),
                      "at_0.5": scores(y, p, 0.5), "at_recall_target": scores(y, p, thr)}  # fmt: skip
    del model, net, best
    torch.cuda.empty_cache()
    return res, preds


runs, run_preds = [], {}
for seed in SEEDS:
    r, pr = train_once(seed)
    runs.append(r)
    run_preds[seed] = pr
    log(f"seed {seed} test_clean", json.dumps(r["test_clean"]))


def spread(split, path):
    vals = [r[split] for r in runs]
    for k in path:
        vals = [v[k] for v in vals]
    return {"mean": float(np.mean(vals)), "std": float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0}


SUMMARY = {split: {"pr_auc": spread(split, ["pr_auc"]), "f1_at_0.5": spread(split, ["at_0.5", "f1"]),
                   "recall_at_target": spread(split, ["at_recall_target", "recall"]),
                   "precision_at_target": spread(split, ["at_recall_target", "precision"])}
           for split in ["test", "test_clean", "scen"]}  # fmt: skip
log("summary over seeds", json.dumps(SUMMARY))
best_run = max(runs, key=lambda r: r["best_val_f1"])  # chosen on validation, not on test
BEST_DIR = f"{MODEL_DIR}/seed{best_run['seed']}"
thr = best_run["threshold_high_recall"]
yt = test["label"].to_numpy()
pt = run_preds[best_run["seed"]]["test"]

# %% [markdown]
# ## Evaluate the best seed: GPU, then CPU fp32 vs CPU int8

# %%
RESULTS = {"environment": ENV, "config": {"model": MODEL, "max_len": MAX_LEN, "epochs": EPOCHS, "batch": BATCH, "lr": LR,
           "seeds": SEEDS, "word_segmentation": "pyvi" if segment else None}, "runs": runs,
           "summary_over_seeds": SUMMARY, "best_seed": best_run["seed"], "threshold_high_recall": thr}  # fmt: skip
RESULTS["gpu_fp32"] = {"roc_auc": float(roc_auc_score(yt, pt)), "pr_auc": float(average_precision_score(yt, pt)),
                       "at_0.5": scores(yt, pt, 0.5), "at_recall_target": scores(yt, pt, thr)}  # fmt: skip
log("test GPU", json.dumps(RESULTS["gpu_fp32"]))

cpu = torch.device("cpu")
torch.set_num_threads(2)
fp32 = AutoModelForSequenceClassification.from_pretrained(BEST_DIR).eval()
int8 = torch.quantization.quantize_dynamic(
    AutoModelForSequenceClassification.from_pretrained(BEST_DIR).eval(), {torch.nn.Linear}, dtype=torch.qint8)


def size_mb(m):
    path = f"/tmp/size_{id(m)}.pt"
    torch.save(m.state_dict(), path)
    size = os.path.getsize(path) / 1e6
    os.remove(path)
    return round(size, 1)


def latency_ms(m, n=100):
    texts = list(test["text"].iloc[:n])
    with torch.no_grad():
        start = time.perf_counter()
        for t in texts:
            enc = tok(t, truncation=True, max_length=MAX_LEN, return_tensors="pt")
            m(**enc)
    return round((time.perf_counter() - start) / n * 1000, 1)


for name, m in [("cpu_fp32", fp32), ("cpu_int8", int8)]:
    p = predict(m, ds["test"], cpu, batch=32)
    RESULTS[name] = {"roc_auc": float(roc_auc_score(yt, p)), "pr_auc": float(average_precision_score(yt, p)),
                     "at_0.5": scores(yt, p, 0.5), "at_recall_target": scores(yt, p, thr),
                     "size_mb": size_mb(m), "latency_ms_per_message_2_threads": latency_ms(m)}  # fmt: skip
    log(name, json.dumps(RESULTS[name]))
    if name == "cpu_int8":
        torch.save(m.state_dict(), f"{BEST_DIR}/int8_state_dict.pt")
        pd.DataFrame({"message": test["message"], "label": yt, "phobert_fp32": pt, "phobert_int8": p}).to_csv(
            f"{OUT}/test_predictions.csv", index=False)  # fmt: skip

# %% [markdown]
# ## Report

# %%
RESULTS["runtime_s"] = round(time.time() - T0, 1)
json.dump(RESULTS, open(f"{OUT}/metrics.json", "w"), indent=1)
rows = []
for name in ["gpu_fp32", "cpu_fp32", "cpu_int8"]:
    r = RESULTS[name]
    a, h = r["at_0.5"], r["at_recall_target"]
    rows.append(f"| {name} | {r['pr_auc']:.3f} | {a['precision']:.3f} | {a['recall']:.3f} | {a['f1']:.3f} | "
                f"{h['precision']:.3f} / {h['recall']:.3f} | {r.get('size_mb', '–')} | {r.get('latency_ms_per_message_2_threads', '–')} |")  # fmt: skip
report = f"""# Scam SMS, PhoBERT: results

- {MODEL}, {EPOCHS} epochs, max {MAX_LEN} tokens, seeds {SEEDS}; rows below = best seed (by validation F1)
- Official test split ({len(test)} messages); high-recall threshold {thr:.3f} chosen on validation
- Compare with `scam_sms_classic` (same test set; that notebook also reports a test set without near-duplicates)

| Variant | PR-AUC | Precision@0.5 | Recall@0.5 | F1@0.5 | P / R @ high-recall | Size MB | ms / message (CPU, 2 threads) |
|---|---|---|---|---|---|---|---|
{chr(10).join(rows)}

## Over {len(SEEDS)} seeds (mean ± std)

| Split | PR-AUC | F1@0.5 | Precision / Recall @ high-recall threshold |
|---|---|---|---|
{chr(10).join(f"| {sp} | {v['pr_auc']['mean']:.3f} ± {v['pr_auc']['std']:.3f} | {v['f1_at_0.5']['mean']:.3f} ± {v['f1_at_0.5']['std']:.3f} | {v['precision_at_target']['mean']:.3f} / {v['recall_at_target']['mean']:.3f} |" for sp, v in SUMMARY.items())}

`test_clean` = test without near-duplicates of train; `scen` = Alune scenario set (same as the classic notebook).
Word segmentation: {"pyvi" if segment else "off"}.

Int8 = dynamic quantization of the Linear layers (PyTorch). Runtime {RESULTS['runtime_s'] / 60:.1f} min.
"""
Path(f"{OUT}/REPORT.md").write_text(report, encoding="utf-8")
print(report)
archive = shutil.make_archive("/kaggle/working/alune_scam_phobert_output", "zip", OUT)
print(archive, f"{os.path.getsize(archive) / 1e6:.1f} MB")
