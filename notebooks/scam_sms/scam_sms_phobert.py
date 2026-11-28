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
# Note: PhoBERT was pre-trained on word-segmented text (VnCoreNLP). Raw syllables are used
# here for simplicity; the report states it.

# %%
SEED = 42
MODEL = "vinai/phobert-base-v2"
MAX_LEN = 128
EPOCHS = 4
BATCH = 32
LR = 2e-5
TARGET_RECALL = 0.95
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


train = pd.read_csv(f"{BASE}/train.csv", encoding="utf-8-sig").dropna()
test = pd.read_csv(f"{BASE}/test.csv", encoding="utf-8-sig").dropna()
train["text"], test["text"] = train["message"].map(normalize), test["message"].map(normalize)
fit, val = train_test_split(train, test_size=0.1, random_state=SEED, stratify=train["label"])
log("fit", len(fit), "val", len(val), "test", len(test))

tok = AutoTokenizer.from_pretrained(MODEL)


def encode(frame):
    enc = tok(list(frame["text"]), truncation=True, max_length=MAX_LEN, padding="max_length", return_tensors="pt")
    return torch.utils.data.TensorDataset(enc["input_ids"], enc["attention_mask"],
                                          torch.tensor(frame["label"].to_numpy(), dtype=torch.long))  # fmt: skip


ds = {"fit": encode(fit), "val": encode(val), "test": encode(test)}
lengths = [len(tok(t)["input_ids"]) for t in test["text"]]
log("tokens per test message: median", int(np.median(lengths)), "share truncated", round(np.mean(np.array(lengths) > MAX_LEN), 3))

# %% [markdown]
# ## Fine-tune (both GPUs with DataParallel when available)

# %%
model = AutoModelForSequenceClassification.from_pretrained(MODEL, num_labels=2).to(dev)
net = torch.nn.DataParallel(model) if GPUS > 1 else model
loader = torch.utils.data.DataLoader(ds["fit"], batch_size=BATCH, shuffle=True)
opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
steps = EPOCHS * len(loader)
sched = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps)
scaler = torch.cuda.amp.GradScaler()


def predict(m, dataset, device, batch=64):
    m.eval()
    probs = []
    with torch.no_grad():
        for ids, mask, _ in torch.utils.data.DataLoader(dataset, batch_size=batch):
            with torch.autocast(device.type, dtype=torch.float16, enabled=device.type == "cuda"):
                logits = m(input_ids=ids.to(device), attention_mask=mask.to(device)).logits
            probs.append(torch.softmax(logits.float(), -1)[:, 1].cpu().numpy())
    return np.concatenate(probs)


best_f1, history = -1, []
for epoch in range(EPOCHS):
    net.train()
    total = 0
    for ids, mask, y in loader:
        opt.zero_grad(set_to_none=True)
        with torch.autocast("cuda", dtype=torch.float16):
            out = net(input_ids=ids.to(dev), attention_mask=mask.to(dev), labels=y.to(dev))
            loss = out.loss.mean()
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
    log(json.dumps(history[-1]))
    if f1 > best_f1:
        best_f1 = f1
        model.save_pretrained(MODEL_DIR)
        tok.save_pretrained(MODEL_DIR)

# %% [markdown]
# ## Evaluate: GPU fp32, CPU fp32, CPU int8

# %%
def scores(y, p, thr):
    pred = (p >= thr).astype(int)
    return {"threshold": float(thr), "precision": float(precision_score(y, pred, zero_division=0)),
            "recall": float(recall_score(y, pred)), "f1": float(f1_score(y, pred))}  # fmt: skip


def threshold_for_recall(y, p, target):
    for t in np.unique(np.round(p, 4))[::-1]:
        if recall_score(y, (p >= t).astype(int)) >= target:
            return float(t)
    return 0.5


best = AutoModelForSequenceClassification.from_pretrained(MODEL_DIR).to(dev)
pv = predict(best, ds["val"], dev)
thr = threshold_for_recall(val["label"].to_numpy(), pv, TARGET_RECALL)  # chosen on validation
yt = test["label"].to_numpy()
pt = predict(best, ds["test"], dev)
RESULTS = {"environment": ENV, "config": {"model": MODEL, "max_len": MAX_LEN, "epochs": EPOCHS, "batch": BATCH, "lr": LR,
           "word_segmentation": False}, "history": history, "threshold_high_recall": thr}  # fmt: skip
RESULTS["gpu_fp32"] = {"roc_auc": float(roc_auc_score(yt, pt)), "pr_auc": float(average_precision_score(yt, pt)),
                       "at_0.5": scores(yt, pt, 0.5), "at_recall_target": scores(yt, pt, thr)}  # fmt: skip
log("test GPU", json.dumps(RESULTS["gpu_fp32"]))

cpu = torch.device("cpu")
torch.set_num_threads(2)
fp32 = AutoModelForSequenceClassification.from_pretrained(MODEL_DIR).eval()
int8 = torch.quantization.quantize_dynamic(
    AutoModelForSequenceClassification.from_pretrained(MODEL_DIR).eval(), {torch.nn.Linear}, dtype=torch.qint8)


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
        torch.save(m.state_dict(), f"{MODEL_DIR}/int8_state_dict.pt")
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

- {MODEL}, {EPOCHS} epochs, max {MAX_LEN} tokens, raw syllables (no word segmentation)
- Official test split ({len(test)} messages); high-recall threshold {thr:.3f} chosen on validation
- Compare with `scam_sms_classic` (same test set; that notebook also reports a test set without near-duplicates)

| Variant | PR-AUC | Precision@0.5 | Recall@0.5 | F1@0.5 | P / R @ high-recall | Size MB | ms / message (CPU, 2 threads) |
|---|---|---|---|---|---|---|---|
{chr(10).join(rows)}

Int8 = dynamic quantization of the Linear layers (PyTorch). Runtime {RESULTS['runtime_s'] / 60:.1f} min.
"""
Path(f"{OUT}/REPORT.md").write_text(report, encoding="utf-8")
print(report)
archive = shutil.make_archive("/kaggle/working/alune_scam_phobert_output", "zip", OUT)
print(archive, f"{os.path.getsize(archive) / 1e6:.1f} MB")
