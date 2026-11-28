# %% [markdown]
# # Alune: sequence models on Alfa Card Transactions (notebook 2/2, GPU)
#
# Reads each application's **last 256 card transactions in order** and predicts default,
# instead of summarizing them into features (notebook 1). Two models train **at the same
# time, one per GPU**: a GRU and a small Transformer. With one GPU they run one after the
# other.
#
# **Before running:** Settings → Accelerator **GPU T4 x2**, Internet **On**. Run with
# `SMOKE = True` first (2 shards), then `SMOKE = False` and "Save & Run All".
# This notebook is independent of notebook 1 (it downloads the data itself), so both can
# run at once. It uses the same train/test split (sorted app_ids, stratified, seed 42), so
# the test metrics are comparable.

# %%
SMOKE = True
N_SHARDS = 2 if SMOKE else 50
DL_WORKERS = 6
PREP_WORKERS = 4
SEQ_LEN = 256
SEED = 42
TEST_SIZE = 0.2
EPOCHS = 2 if SMOKE else 6
BATCH = 512
REPO = "mllab/alfa_ct"
RAW_DIR = "/tmp/alfa_raw_seq"
WORK = "/tmp/alfa_seq"
OUT = "/kaggle/working/output_seq"

# %%
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

for d in (RAW_DIR, WORK, OUT):
    os.makedirs(d, exist_ok=True)
T0 = time.time()


def log(*parts):
    line = f"[{time.time() - T0:7.1f}s] " + " ".join(str(p) for p in parts)
    print(line, flush=True)
    with open(f"{OUT}/run_log.txt", "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


try:
    import torch

    GPUS = torch.cuda.device_count()
    log("torch", torch.__version__, "GPUs", GPUS, [torch.cuda.get_device_name(i) for i in range(GPUS)])
except ImportError:
    GPUS = 0
    log("torch missing")
assert GPUS > 0, "Turn on a GPU accelerator (Settings -> Accelerator -> GPU T4 x2)"

# %% [markdown]
# ## Sequences: download and cut the last 256 transactions, in parallel

# %%
FIELDS = ["app_id", "amnt", "currency", "operation_kind", "card_type", "operation_type",
          "operation_type_group", "ecommerce_flag", "payment_system", "income_flag", "mcc",
          "country", "city", "mcc_category", "day_of_week", "hour", "days_before",
          "weekofyear", "hour_diff", "transaction_number"]  # fmt: skip
F = {n: i for i, n in enumerate(FIELDS)}
CAT = ["currency", "operation_kind", "card_type", "operation_type", "operation_type_group",
       "ecommerce_flag", "payment_system", "income_flag", "mcc", "country", "city",
       "mcc_category", "day_of_week", "hour", "weekofyear"]  # fmt: skip
NUM = ["amnt", "hour_diff", "days_before"]


def last_transactions(values: np.ndarray, counts: np.ndarray, length: int):
    """Right-padded (n_apps, length) windows of each app's most recent transactions,
    ordered by transaction_number. Categorical codes shifted by +1 so 0 means padding."""
    n = len(counts)
    counts = counts.astype(np.int64)
    idx = np.repeat(np.arange(n), counts)
    order = np.lexsort((values[:, F["transaction_number"]], idx))
    v, idx = values[order], idx[order]
    starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
    pos = np.arange(len(idx)) - starts[idx]
    kept = np.minimum(counts, length)
    first = counts - kept
    mask = pos >= first[idx]
    rows, slots = idx[mask], (pos - first[idx])[mask]
    cat = np.zeros((n, length, len(CAT)), dtype=np.int32)
    num = np.zeros((n, length, len(NUM)), dtype=np.float32)
    # codes below 0 (missing) share code 0 -> slot 1; slot 0 stays the padding
    cat[rows, slots] = np.clip(v[mask][:, [F[c] for c in CAT]], 0, None).astype(np.int32) + 1
    hd = np.clip(v[mask][:, F["hour_diff"]], 0, None)
    num[rows, slots, 0] = v[mask][:, F["amnt"]]
    num[rows, slots, 1] = np.log1p(hd)
    num[rows, slots, 2] = v[mask][:, F["days_before"]] / 365.0
    return cat, num, kept


def prepare(path: str) -> str:
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    table = pq.read_table(path)
    col = "transactions" if "transactions" in table.column_names else "history"
    seq = table.column(col).combine_chunks()
    counts = pc.list_value_length(seq).fill_null(0).to_numpy(zero_copy_only=False)
    values = pc.list_flatten(pc.list_flatten(seq)).to_numpy(zero_copy_only=False)
    values = values.astype(np.float64).reshape(-1, len(FIELDS))
    cat, num, kept = last_transactions(values, counts, SEQ_LEN)
    out = Path(WORK) / (Path(path).stem + ".npz")
    np.savez(out, cat=cat.astype(np.int32), num=num.astype(np.float16), length=kept.astype(np.int16),
             app_id=table.column("app_id").to_numpy().astype(np.int64),
             product=table.column("product").to_numpy().astype(np.int64),
             flag=table.column("flag").to_numpy().astype(np.int64))  # fmt: skip
    os.remove(path)
    return str(out)


def download(name: str) -> str:
    from huggingface_hub import hf_hub_download

    for attempt in range(4):
        try:
            return hf_hub_download(REPO, name, repo_type="dataset", local_dir=RAW_DIR)
        except Exception as error:
            log(f"download {name} failed ({error}); retry {attempt + 1}")
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"could not download {name}")


parts = []
with ThreadPoolExecutor(DL_WORKERS) as dl, ProcessPoolExecutor(PREP_WORKERS) as pp:
    jobs = [pp.submit(prepare, f.result()) for f in
            as_completed([dl.submit(download, f"train_{i:03d}.parquet") for i in range(N_SHARDS)])]  # fmt: skip
    for j in as_completed(jobs):
        parts.append(j.result())
        log("prepared", Path(parts[-1]).name)

arrays = [np.load(p) for p in sorted(parts)]
data = {k: np.concatenate([a[k] for a in arrays]) for k in ["cat", "num", "length", "app_id", "product", "flag"]}
order = np.argsort(data["app_id"])
data = {k: v[order] for k, v in data.items()}
vocab = (data["cat"].max(axis=(0, 1)) + 1).tolist()
log("applications", len(data["app_id"]), "default rate", round(float(data["flag"].mean()), 4),
    "median length", float(np.median(data["length"])), "vocab", dict(zip(CAT, vocab, strict=True)))  # fmt: skip

from sklearn.model_selection import train_test_split

train_ids, test_ids = train_test_split(data["app_id"], test_size=TEST_SIZE, random_state=SEED,
                                       stratify=data["flag"])  # fmt: skip
is_test = np.isin(data["app_id"], test_ids)
for k, v in data.items():
    np.save(f"{WORK}/{k}.npy", v)
np.save(f"{WORK}/is_test.npy", is_test)
meta = {"cat": CAT, "num": NUM, "vocab": vocab, "products": int(data["product"].max()) + 1,
        "seq_len": SEQ_LEN, "n": int(len(is_test)), "test": int(is_test.sum())}  # fmt: skip
Path(f"{WORK}/meta.json").write_text(json.dumps(meta))
del arrays, data

# %% [markdown]
# ## Training script (one process per GPU)
# Written to a file and started as separate processes, so each model owns one GPU and
# CUDA works without notebook multiprocessing issues.

# %%
TRAIN_SCRIPT = r'''
import json, sys, time, math
import numpy as np, torch, torch.nn as nn
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss, roc_curve

arch, work, out, epochs, batch, seed = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
torch.manual_seed(seed); np.random.seed(seed)
dev = torch.device("cuda")
meta = json.load(open(f"{work}/meta.json"))
cat = np.load(f"{work}/cat.npy", mmap_mode="r"); num = np.load(f"{work}/num.npy", mmap_mode="r")
length = np.load(f"{work}/length.npy"); product = np.load(f"{work}/product.npy")
flag = np.load(f"{work}/flag.npy"); app_id = np.load(f"{work}/app_id.npy"); is_test = np.load(f"{work}/is_test.npy")
train_idx = np.where(~is_test)[0]; test_idx = np.where(is_test)[0]
rng = np.random.default_rng(seed); rng.shuffle(train_idx)
n_val = len(train_idx) // 10
val_idx, fit_idx = train_idx[:n_val], train_idx[n_val:]

def emb_dim(v): return int(min(32, round(1.6 * v ** 0.56)) + 1)

class Encoder(nn.Module):
    def __init__(self, d=128):
        super().__init__()
        self.embs = nn.ModuleList([nn.Embedding(v + 1, emb_dim(v), padding_idx=0) for v in meta["vocab"]])
        width = sum(emb_dim(v) for v in meta["vocab"]) + len(meta["num"])
        self.proj = nn.Sequential(nn.Linear(width, d), nn.GELU())
    def forward(self, c, x):
        e = torch.cat([emb(c[..., i]) for i, emb in enumerate(self.embs)] + [x], dim=-1)
        return self.proj(e)

class Model(nn.Module):
    def __init__(self, arch, d=128):
        super().__init__()
        self.arch, self.enc = arch, Encoder(d)
        if arch == "gru":
            self.rnn = nn.GRU(d, d, num_layers=1, batch_first=True)
        else:
            layer = nn.TransformerEncoderLayer(d, 4, 4 * d, dropout=0.1, batch_first=True, norm_first=True)
            self.tf = nn.TransformerEncoder(layer, 2)
            self.pos = nn.Embedding(meta["seq_len"], d)
        self.prod = nn.Embedding(meta["products"] + 1, 8)
        self.head = nn.Sequential(nn.Linear(d + 8, 64), nn.GELU(), nn.Dropout(0.1), nn.Linear(64, 1))
    def forward(self, c, x, lens, p):
        h = self.enc(c, x)
        if self.arch == "gru":
            packed = nn.utils.rnn.pack_padded_sequence(h, lens.clamp(min=1).cpu(), batch_first=True, enforce_sorted=False)
            _, last = self.rnn(packed); z = last[-1]
        else:
            L = h.shape[1]
            h = h + self.pos(torch.arange(L, device=h.device))[None]
            pad = torch.arange(L, device=h.device)[None] >= lens[:, None]
            pad[:, 0] = False  # an app without transactions still attends to one slot
            h = self.tf(h, src_key_padding_mask=pad)
            keep = (~pad).float().unsqueeze(-1)
            z = (h * keep).sum(1) / keep.sum(1).clamp(min=1)
        return self.head(torch.cat([z, self.prod(p)], dim=-1)).squeeze(-1)

def batches(idx, shuffle):
    idx = idx.copy()
    if shuffle: np.random.shuffle(idx)
    for i in range(0, len(idx), batch):
        b = np.sort(idx[i:i + batch])
        yield (torch.from_numpy(np.asarray(cat[b])).long().to(dev, non_blocking=True),
               torch.from_numpy(np.asarray(num[b])).float().to(dev, non_blocking=True),
               torch.from_numpy(length[b].astype(np.int64)).to(dev),
               torch.from_numpy(product[b]).long().to(dev),
               torch.from_numpy(flag[b]).float().to(dev), b)

def predict(model, idx):
    model.eval(); ps, ids = [], []
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16):
        for c, x, l, p, y, b in batches(idx, False):
            ps.append(torch.sigmoid(model(c, x, l, p).float()).cpu().numpy()); ids.append(b)
    order = np.argsort(np.concatenate(ids))
    return np.concatenate(ps)[order], np.sort(np.concatenate(ids))

model = Model(arch).to(dev)
opt = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-2)
steps = epochs * math.ceil(len(fit_idx) / batch)
sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=1e-3, total_steps=steps)
scaler = torch.cuda.amp.GradScaler()
loss_fn = nn.BCEWithLogitsLoss()
best, best_state, history = -1, None, []
t0 = time.time()
for epoch in range(epochs):
    model.train(); total = 0
    for c, x, l, p, y, _ in batches(fit_idx, True):
        opt.zero_grad(set_to_none=True)
        with torch.autocast("cuda", dtype=torch.float16):
            loss = loss_fn(model(c, x, l, p), y)
        scaler.scale(loss).backward(); scaler.unscale_(opt)
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        scaler.step(opt); scaler.update(); sched.step(); total += loss.item() * len(y)
    pv, iv = predict(model, val_idx)
    auc = roc_auc_score(flag[iv], pv)
    history.append({"epoch": epoch + 1, "train_loss": total / len(fit_idx), "val_auc": float(auc), "minutes": round((time.time() - t0) / 60, 1)})
    print(json.dumps({"arch": arch, **history[-1]}), flush=True)
    if auc > best:
        best, best_state = auc, {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

model.load_state_dict(best_state)
pt, it = predict(model, test_idx)
y = flag[it]
fpr, tpr, _ = roc_curve(y, pt)
rng = np.random.default_rng(seed); boots = []
for _ in range(300):
    s = rng.integers(0, len(y), len(y))
    if y[s].min() != y[s].max(): boots.append(roc_auc_score(y[s], pt[s]))
res = {"arch": arch, "params": sum(p.numel() for p in model.parameters()), "best_val_auc": float(best),
       "test": {"auc": float(roc_auc_score(y, pt)), "pr_auc": float(average_precision_score(y, pt)),
                "ks": float(np.max(tpr - fpr)), "brier_uncalibrated": float(brier_score_loss(y, pt)),
                "base_rate": float(y.mean())},
       "test_auc_95ci": [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
       "history": history, "train_minutes": round((time.time() - t0) / 60, 1)}
json.dump(res, open(f"{out}/{arch}_metrics.json", "w"), indent=1)
import pandas as pd
pd.DataFrame({"app_id": app_id[it], "flag": y, f"{arch}_pred": pt}).to_parquet(f"{out}/{arch}_test_predictions.parquet", index=False)
torch.save(best_state, f"{out}/{arch}_state_dict.pt")
print(json.dumps({k: v for k, v in res.items() if k != "history"}), flush=True)
'''
Path(f"{WORK}/train_seq.py").write_text(TRAIN_SCRIPT)

# %%
archs = ["gru", "transformer"]
procs = []
for i, arch in enumerate(archs):
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": str(i % GPUS)}
    cmd = [sys.executable, f"{WORK}/train_seq.py", arch, WORK, OUT, str(EPOCHS), str(BATCH), str(SEED)]
    fh = open(f"{OUT}/{arch}_train.log", "w")
    procs.append((arch, subprocess.Popen(cmd, env=env, stdout=fh, stderr=subprocess.STDOUT), fh))
    log("started", arch, "on GPU", i % GPUS)
    if GPUS == 1:  # one GPU: run one after the other
        procs[-1][1].wait()

while any(p.poll() is None for _, p, _ in procs):
    time.sleep(60)
    for arch, _, _ in procs:
        tail = Path(f"{OUT}/{arch}_train.log").read_text().strip().splitlines()[-1:]
        log(arch, tail[0][:200] if tail else "starting")
for arch, p, fh in procs:
    fh.close()
    log(arch, "exit code", p.returncode)
    if p.returncode:
        print(Path(f"{OUT}/{arch}_train.log").read_text()[-3000:])

# %% [markdown]
# ## Report and outputs
# Download **`/kaggle/working/alune_alfa_sequence_output.zip`**: `REPORT_seq.md`,
# `{gru,transformer}_metrics.json` (test AUC with 95% CI, history per epoch),
# `*_test_predictions.parquet` (same test app_ids as notebook 1, so the models can be
# compared or averaged), `*_state_dict.pt` (weights), `*_train.log`, `run_log.txt`.

# %%
rows = []
for arch in archs:
    f = Path(f"{OUT}/{arch}_metrics.json")
    if f.exists():
        r = json.loads(f.read_text())
        t, ci = r["test"], r["test_auc_95ci"]
        rows.append(f"| {arch} | {r['params']:,} | {t['auc']:.3f} [{ci[0]:.3f}, {ci[1]:.3f}] | "
                    f"{t['pr_auc']:.3f} | {t['ks']:.3f} | {r['train_minutes']} |")  # fmt: skip
report = f"""# Alfa sequence models: results{' (SMOKE RUN)' if SMOKE else ''}

- {meta['n']:,} applications ({N_SHARDS} of 50 shards), last {SEQ_LEN} transactions each,
  holdout test {meta['test']:,} (same split as notebook 1), {GPUS} GPU(s)

| Model | Parameters | Test AUC [95% CI] | PR-AUC | KS | Train min |
|---|---|---|---|---|---|
{chr(10).join(rows)}

Probabilities are not calibrated (compare AUC / PR-AUC with notebook 1, not Brier).
Runtime: {(time.time() - T0) / 60:.1f} min.
"""
Path(f"{OUT}/REPORT_seq.md").write_text(report, encoding="utf-8")
print(report)
archive = shutil.make_archive("/kaggle/working/alune_alfa_sequence_output", "zip", OUT)
print(archive, f"{os.path.getsize(archive) / 1e6:.1f} MB")
