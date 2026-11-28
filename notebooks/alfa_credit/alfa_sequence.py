# %% [markdown]
# # Alune: sequence models on Alfa Card Transactions (notebook 2/2, GPU)
#
# Reads each application's **last 256 card transactions in order** and predicts default.
# Two architectures, each trained with several seeds:
# - **GRU:** bidirectional, pooling = last state + mean + max over the sequence;
# - **Transformer:** 3 layers, pooling = mean + max.
#
# Jobs are queued over the GPUs (one model per GPU at a time), with early stopping on a
# validation set and a wall-clock budget so the run ends before Kaggle's session limit.
# Results are saved after every job, and the test predictions of all runs are ensembled.
#
# **Before running:** Settings → Accelerator **GPU T4 x2**, Internet **On**. Run with
# `SMOKE = True` first, then `SMOKE = False` and "Save & Run All".
# Same train/test split as notebook 1 (sorted app_ids, stratified, seed 42).

# %%
SMOKE = True
N_SHARDS = 2 if SMOKE else 50
DL_WORKERS = 6
PREP_WORKERS = 4
SEQ_LEN = 256
SPLIT_SEED = 42
TEST_SIZE = 0.2
VAL_FRACTION = 0.05  # of the training part, fixed for every job (used for early stopping and blending)
ARCHS = ["gru", "transformer"]
SEEDS = [42] if SMOKE else [42, 43, 44]
EPOCHS = 2 if SMOKE else 20
PATIENCE = 4  # epochs without a better validation AUC before stopping
BATCH = {"gru": 1024, "transformer": 512}
LR = 1.5e-3
MAX_HOURS = 10.5  # Kaggle stops a session at 12 h and loses the outputs: stop earlier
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

for d in (RAW_DIR, WORK, OUT):
    os.makedirs(d, exist_ok=True)
T0 = time.time()
DEADLINE = T0 + MAX_HOURS * 3600


def log(*parts):
    line = f"[{time.time() - T0:8.1f}s] " + " ".join(str(p) for p in parts)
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
log("disk free GB: /tmp", round(shutil.disk_usage("/tmp").free / 1e9, 1))

# %% [markdown]
# ## Sequences: download and cut the last 256 transactions, in parallel
# The full data is about a million applications: the arrays are written straight into
# memory-mapped files (int16 codes), never concatenated in RAM.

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
    cat = np.zeros((n, length, len(CAT)), dtype=np.int16)
    num = np.zeros((n, length, len(NUM)), dtype=np.float16)
    # codes below 0 (missing) share code 0 -> slot 1; slot 0 stays the padding
    cat[rows, slots] = np.clip(v[mask][:, [F[c] for c in CAT]], 0, 32000).astype(np.int16) + 1
    hd = np.clip(v[mask][:, F["hour_diff"]], 0, None)
    num[rows, slots, 0] = v[mask][:, F["amnt"]]
    num[rows, slots, 1] = np.log1p(hd)
    num[rows, slots, 2] = v[mask][:, F["days_before"]] / 365.0
    return cat, num, kept.astype(np.int16)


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
    np.savez(out, cat=cat, num=num, length=kept,
             app_id=table.column("app_id").to_numpy().astype(np.int64),
             product=table.column("product").to_numpy().astype(np.int64),
             flag=table.column("flag").to_numpy().astype(np.int64))  # fmt: skip
    os.remove(path)
    return str(out)


def merge(parts: list, work: str, seq_len: int) -> dict:
    """Writes the per-shard files into one memory-mapped array per field, one shard at a
    time (deleting each shard file), and returns the vocabulary sizes and counts."""
    sizes = []
    for p in parts:
        with np.load(p) as z:
            sizes.append(len(z["app_id"]))
    total = sum(sizes)
    shapes = {"cat": ((total, seq_len, len(CAT)), np.int16), "num": ((total, seq_len, len(NUM)), np.float16),
              "length": ((total,), np.int16), "app_id": ((total,), np.int64),
              "product": ((total,), np.int64), "flag": ((total,), np.int64)}  # fmt: skip
    out = {k: np.lib.format.open_memmap(f"{work}/{k}.npy", mode="w+", dtype=d, shape=s)
           for k, (s, d) in shapes.items()}  # fmt: skip
    vocab = np.zeros(len(CAT), dtype=np.int64)
    start = 0
    for p, n in zip(parts, sizes, strict=True):
        with np.load(p) as z:
            arrays = {k: z[k] for k in shapes}
        for k, arr in arrays.items():
            out[k][start:start + n] = arr
        vocab = np.maximum(vocab, arrays["cat"].max(axis=(0, 1)))
        start += n
        os.remove(p)
    for a in out.values():
        a.flush()
    return {"n": total, "vocab": (vocab + 1).tolist()}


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
    downloads = [dl.submit(download, f"train_{i:03d}.parquet") for i in range(N_SHARDS)]
    jobs = [pp.submit(prepare, f.result()) for f in as_completed(downloads)]
    for j in as_completed(jobs):
        parts.append(j.result())
        log("prepared", Path(parts[-1]).name, f"({len(parts)}/{N_SHARDS})")

info = merge(sorted(parts), WORK, SEQ_LEN)
app_id = np.load(f"{WORK}/app_id.npy")
flag = np.load(f"{WORK}/flag.npy")
assert len(np.unique(app_id)) == len(app_id), "same app_id twice"
from sklearn.model_selection import train_test_split

order = np.argsort(app_id)  # notebook 1 splits the sorted app_ids: same split here
train_ids, test_ids = train_test_split(app_id[order], test_size=TEST_SIZE, random_state=SPLIT_SEED,
                                       stratify=flag[order])  # fmt: skip
is_test = np.isin(app_id, test_ids)
rng = np.random.default_rng(SPLIT_SEED)
val_ids = rng.choice(np.sort(train_ids), size=int(len(train_ids) * VAL_FRACTION), replace=False)
is_val = np.isin(app_id, val_ids)
np.save(f"{WORK}/is_test.npy", is_test)
np.save(f"{WORK}/is_val.npy", is_val)
meta = {"cat": CAT, "num": NUM, "vocab": info["vocab"], "products": int(np.load(f"{WORK}/product.npy").max()) + 1,
        "seq_len": SEQ_LEN, "n": info["n"], "test": int(is_test.sum()), "val": int(is_val.sum()),
        "default_rate": float(flag.mean())}  # fmt: skip
Path(f"{WORK}/meta.json").write_text(json.dumps(meta))
Path(f"{OUT}/data.json").write_text(json.dumps(meta, indent=1))
log("data", json.dumps({k: v for k, v in meta.items() if k not in ("cat", "vocab")}))
log("vocab", dict(zip(CAT, info["vocab"], strict=True)))

# %% [markdown]
# ## Training script (one process per job, one job per GPU)

# %%
TRAIN_SCRIPT = r'''
import json, math, sys, time
import numpy as np, torch, torch.nn as nn
from sklearn.metrics import roc_auc_score, average_precision_score, brier_score_loss, roc_curve

cfg = json.loads(sys.argv[1])
arch, seed, work, out = cfg["arch"], cfg["seed"], cfg["work"], cfg["out"]
torch.manual_seed(seed); np.random.seed(seed)
torch.backends.cuda.matmul.allow_tf32 = True
dev = torch.device("cuda")
meta = json.load(open(f"{work}/meta.json"))
L = meta["seq_len"]
cat = np.load(f"{work}/cat.npy", mmap_mode="r"); num = np.load(f"{work}/num.npy", mmap_mode="r")
length = np.load(f"{work}/length.npy").astype(np.int64); product = np.load(f"{work}/product.npy")
flag = np.load(f"{work}/flag.npy"); app_id = np.load(f"{work}/app_id.npy")
is_test = np.load(f"{work}/is_test.npy"); is_val = np.load(f"{work}/is_val.npy")
fit_idx = np.where(~is_test & ~is_val)[0]; val_idx = np.where(is_val)[0]; test_idx = np.where(is_test)[0]

def emb_dim(v): return int(min(48, round(1.8 * v ** 0.56)) + 1)

class Encoder(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.embs = nn.ModuleList([nn.Embedding(v + 1, emb_dim(v), padding_idx=0) for v in meta["vocab"]])
        width = sum(emb_dim(v) for v in meta["vocab"]) + len(meta["num"])
        self.proj = nn.Sequential(nn.Dropout(0.1), nn.Linear(width, d), nn.LayerNorm(d), nn.GELU())
    def forward(self, c, x):
        e = torch.cat([emb(c[..., i]) for i, emb in enumerate(self.embs)] + [x], dim=-1)
        return self.proj(e)

def pool(h, lens):
    keep = (torch.arange(h.shape[1], device=h.device)[None] < lens.clamp(min=1)[:, None]).unsqueeze(-1)
    mean = (h * keep).sum(1) / keep.sum(1)
    mx = h.masked_fill(~keep, -1e4).max(1).values
    return mean, mx

class Model(nn.Module):
    def __init__(self, arch, d=128):
        super().__init__()
        self.arch, self.enc = arch, Encoder(d)
        if arch == "gru":
            self.rnn = nn.GRU(d, d, num_layers=2, batch_first=True, bidirectional=True, dropout=0.1)
            width = 6 * d
        else:
            layer = nn.TransformerEncoderLayer(d, 8, 4 * d, dropout=0.1, activation="gelu", batch_first=True, norm_first=True)
            self.tf = nn.TransformerEncoder(layer, 3, enable_nested_tensor=False)
            self.pos = nn.Embedding(L, d)
            width = 2 * d
        self.prod = nn.Embedding(meta["products"] + 1, 8)
        self.head = nn.Sequential(nn.Linear(width + 9, 256), nn.GELU(), nn.Dropout(0.2),
                                  nn.Linear(256, 64), nn.GELU(), nn.Dropout(0.1), nn.Linear(64, 1))
    def forward(self, c, x, lens, p):
        h = self.enc(c, x)
        if self.arch == "gru":
            packed = nn.utils.rnn.pack_padded_sequence(h, lens.clamp(min=1).cpu(), batch_first=True, enforce_sorted=False)
            o, last = self.rnn(packed)
            o, _ = nn.utils.rnn.pad_packed_sequence(o, batch_first=True, total_length=h.shape[1])
            mean, mx = pool(o.float(), lens)
            z = torch.cat([last[-2], last[-1], mean, mx], -1)
        else:
            h = h + self.pos(torch.arange(h.shape[1], device=h.device))[None]
            pad = torch.arange(h.shape[1], device=h.device)[None] >= lens.clamp(min=1)[:, None]
            h = self.tf(h, src_key_padding_mask=pad)
            mean, mx = pool(h.float(), lens)
            z = torch.cat([mean, mx], -1)
        extra = torch.log1p(lens.float()).unsqueeze(-1) / 6.0
        return self.head(torch.cat([z, self.prod(p), extra], -1)).squeeze(-1)

def batches(idx, size, shuffle, rng=None):
    idx = rng.permutation(idx) if shuffle else idx
    for i in range(0, len(idx), size):
        b = np.sort(idx[i:i + size])
        yield (torch.from_numpy(cat[b].astype(np.int64)).to(dev, non_blocking=True),
               torch.from_numpy(num[b].astype(np.float32)).to(dev, non_blocking=True),
               torch.from_numpy(length[b]).to(dev), torch.from_numpy(product[b]).to(dev),
               torch.from_numpy(flag[b].astype(np.float32)).to(dev), b)

def predict(model, idx):
    model.eval(); ps = []
    idx = np.sort(idx)
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16):
        for c, x, l, p, y, b in batches(idx, cfg["batch"] * 2, False):
            ps.append(torch.sigmoid(model(c, x, l, p).float()).cpu().numpy())
    return np.concatenate(ps), idx

def metrics(y, p):
    fpr, tpr, _ = roc_curve(y, p)
    return {"auc": float(roc_auc_score(y, p)), "pr_auc": float(average_precision_score(y, p)),
            "ks": float(np.max(tpr - fpr)), "brier_uncalibrated": float(brier_score_loss(y, p)),
            "base_rate": float(y.mean())}

model = Model(arch).to(dev)
opt = torch.optim.AdamW(model.parameters(), lr=cfg["lr"], weight_decay=2e-2, betas=(0.9, 0.99))
per_epoch = math.ceil(len(fit_idx) / cfg["batch"])
total = cfg["epochs"] * per_epoch
warm = min(per_epoch, total // 10 + 1)
sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: (s + 1) / warm if s < warm else
        0.05 + 0.95 * 0.5 * (1 + math.cos(math.pi * (s - warm) / max(1, total - warm))))
scaler = torch.amp.GradScaler("cuda")
loss_fn = nn.BCEWithLogitsLoss()
rng = np.random.default_rng(seed)
best, bad, history, t0 = -1.0, 0, [], time.time()
state_path = f"{out}/{arch}_seed{seed}_state.pt"
for epoch in range(cfg["epochs"]):
    started = time.time()
    model.train(); loss_sum = 0.0
    for c, x, l, p, y, _ in batches(fit_idx, cfg["batch"], True, rng):
        opt.zero_grad(set_to_none=True)
        with torch.autocast("cuda", dtype=torch.float16):
            loss = loss_fn(model(c, x, l, p), y)
        scaler.scale(loss).backward(); scaler.unscale_(opt)
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        scaler.step(opt); scaler.update(); sched.step(); loss_sum += loss.item() * len(y)
    pv, iv = predict(model, val_idx)
    auc = float(roc_auc_score(flag[iv], pv))
    took = time.time() - started
    history.append({"epoch": epoch + 1, "train_loss": loss_sum / len(fit_idx), "val_auc": auc,
                    "epoch_min": round(took / 60, 2), "lr": sched.get_last_lr()[0]})
    print(json.dumps({"arch": arch, "seed": seed, **history[-1]}), flush=True)
    if auc > best:
        best, bad = auc, 0
        torch.save(model.state_dict(), state_path)
    else:
        bad += 1
    if bad >= cfg["patience"]:
        print("early stop", flush=True); break
    if time.time() + 1.3 * took + 120 > cfg["deadline"]:
        print("time budget: stop training", flush=True); break

model.load_state_dict(torch.load(state_path, map_location=dev))
res = {"arch": arch, "seed": seed, "params": sum(p.numel() for p in model.parameters()), "best_val_auc": best,
       "epochs_run": len(history), "history": history}
import pandas as pd
for split, idx in [("val", val_idx), ("test", test_idx)]:
    p, i = predict(model, idx)
    res[split] = metrics(flag[i], p)
    pd.DataFrame({"app_id": app_id[i], "flag": flag[i], "pred": p}).to_parquet(f"{out}/{arch}_seed{seed}_{split}_predictions.parquet", index=False)
res["train_minutes"] = round((time.time() - t0) / 60, 1)
json.dump(res, open(f"{out}/{arch}_seed{seed}_metrics.json", "w"), indent=1)
print("done", json.dumps(res["test"]), flush=True)
'''
Path(f"{WORK}/train_seq.py").write_text(TRAIN_SCRIPT)

# %% [markdown]
# ## Report: every finished run, mean ± std per architecture, and ensembles

# %%
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve


def full_metrics(y, p, boot=300):
    fpr, tpr, _ = roc_curve(y, p)
    rng = np.random.default_rng(SPLIT_SEED)
    aucs = []
    for _ in range(boot):
        s = rng.integers(0, len(y), len(y))
        if y[s].min() != y[s].max():
            aucs.append(roc_auc_score(y[s], p[s]))
    return {"auc": float(roc_auc_score(y, p)), "pr_auc": float(average_precision_score(y, p)),
            "ks": float(np.max(tpr - fpr)),
            "auc_95ci": [float(np.percentile(aucs, 2.5)), float(np.percentile(aucs, 97.5))]}  # fmt: skip


def write_report(final: bool = False):
    runs = [json.loads(p.read_text()) for p in sorted(Path(OUT).glob("*_seed*_metrics.json"))]
    if not runs:
        return
    summary = {"runs": runs, "data": meta, "ensembles": {}, "by_arch": {}}
    rows = [f"| {r['arch']} | {r['seed']} | {r['epochs_run']} | {r['best_val_auc']:.4f} | {r['test']['auc']:.4f} | "
            f"{r['test']['pr_auc']:.4f} | {r['test']['ks']:.4f} | {r['train_minutes']} |" for r in runs]  # fmt: skip
    for arch in ARCHS:
        a = [r["test"]["auc"] for r in runs if r["arch"] == arch]
        if a:
            summary["by_arch"][arch] = {"runs": len(a), "auc_mean": float(np.mean(a)),
                                        "auc_std": float(np.std(a, ddof=1)) if len(a) > 1 else 0.0}  # fmt: skip
    ens_rows = []
    if final:  # average the probabilities of the runs; test ids are identical across runs
        for split in ["val", "test"]:
            frames = {}
            for r in runs:
                f = pd.read_parquet(f"{OUT}/{r['arch']}_seed{r['seed']}_{split}_predictions.parquet")
                frames[f"{r['arch']}_{r['seed']}"] = f.set_index("app_id")
            base = next(iter(frames.values()))
            table = pd.DataFrame({"flag": base["flag"], **{k: f["pred"].reindex(base.index) for k, f in frames.items()}})
            groups = {a: [c for c in table.columns if c.startswith(a + "_")] for a in ARCHS}
            groups["all"] = [c for c in table.columns if c != "flag"]
            for name, cols in groups.items():
                if cols:
                    table[f"ensemble_{name}"] = table[cols].mean(axis=1)
                    if split == "test":
                        m = full_metrics(table["flag"].to_numpy(), table[f"ensemble_{name}"].to_numpy())
                        summary["ensembles"][name] = {"runs": len(cols), **m}
                        ens_rows.append(f"| {name} | {len(cols)} | {m['auc']:.4f} [{m['auc_95ci'][0]:.4f}, "
                                        f"{m['auc_95ci'][1]:.4f}] | {m['pr_auc']:.4f} | {m['ks']:.4f} |")  # fmt: skip
            table.reset_index().to_parquet(f"{OUT}/ensemble_{split}_predictions.parquet", index=False)
    Path(f"{OUT}/summary.json").write_text(json.dumps(summary, indent=1))
    by_arch = "\n".join(f"- {a}: test AUC {v['auc_mean']:.4f} ± {v['auc_std']:.4f} over {v['runs']} seed(s)"
                        for a, v in summary["by_arch"].items())  # fmt: skip
    ens = ("\n## Ensembles (mean probability), holdout test\n\n| Models | Runs | AUC [95% CI] | PR-AUC | KS |\n"
           "|---|---|---|---|---|\n" + "\n".join(ens_rows) + "\n") if ens_rows else ""
    report = f"""# Alfa sequence models: results{' (SMOKE RUN)' if SMOKE else ''}

- {meta['n']:,} applications ({N_SHARDS} of 50 shards), default rate {meta['default_rate']:.2%},
  last {SEQ_LEN} transactions, holdout test {meta['test']:,}, validation {meta['val']:,}, {GPUS} GPU(s)
- Early stopping on validation AUC (patience {PATIENCE}, max {EPOCHS} epochs); test used only for reporting

| Model | Seed | Epochs | Val AUC | Test AUC | Test PR-AUC | Test KS | Minutes |
|---|---|---|---|---|---|---|---|
{chr(10).join(rows)}

{by_arch}
{ens}
Probabilities are not calibrated (compare AUC / PR-AUC with notebook 1, not Brier).
Runtime so far: {(time.time() - T0) / 60:.1f} min.
"""
    Path(f"{OUT}/REPORT_seq.md").write_text(report, encoding="utf-8")
    if final:
        print(report)


# %% [markdown]
# ## Train: a queue of (architecture, seed) jobs over the GPUs

# %%
queue = [(arch, seed) for seed in SEEDS for arch in ARCHS]
running: dict = {}  # gpu -> (process, arch, seed, log file, start)
durations: dict = {}
last_print = 0.0
while queue or running:
    for gpu in range(GPUS):
        if gpu in running or not queue:
            continue
        arch, seed = queue.pop(0)
        needed = durations.get(arch, 0)
        if needed and time.time() + needed * 1.1 > DEADLINE:
            log("skip", arch, seed, "not enough time left")
            continue
        cfg = {"arch": arch, "seed": seed, "work": WORK, "out": OUT, "epochs": EPOCHS, "patience": PATIENCE,
               "batch": BATCH[arch], "lr": LR, "deadline": DEADLINE}  # fmt: skip
        fh = open(f"{OUT}/{arch}_seed{seed}_train.log", "w")
        env = {**os.environ, "CUDA_VISIBLE_DEVICES": str(gpu)}
        proc = subprocess.Popen([sys.executable, f"{WORK}/train_seq.py", json.dumps(cfg)], env=env, stdout=fh,
                                stderr=subprocess.STDOUT)  # fmt: skip
        running[gpu] = (proc, arch, seed, fh, time.time())
        log("started", arch, "seed", seed, "on GPU", gpu)
    time.sleep(10)
    for gpu, (proc, arch, seed, fh, start) in list(running.items()):
        if proc.poll() is None:
            continue
        fh.close()
        del running[gpu]
        log("finished", arch, "seed", seed, "exit", proc.returncode, f"{(time.time() - start) / 60:.1f} min")
        if proc.returncode:
            print(Path(f"{OUT}/{arch}_seed{seed}_train.log").read_text()[-3000:])
        else:
            durations[arch] = time.time() - start
        write_report()
    if time.time() - last_print > 300:
        last_print = time.time()
        for gpu, (_, arch, seed, _, _) in running.items():
            tail = Path(f"{OUT}/{arch}_seed{seed}_train.log").read_text().strip().splitlines()[-1:]
            log(arch, seed, tail[0][:220] if tail else "starting")

assert list(Path(OUT).glob("*_seed*_metrics.json")), "no job finished: read the *_train.log files above"

# %% [markdown]
# ## Final report and outputs
# Download **`/kaggle/working/alune_alfa_sequence_output.zip`**: `REPORT_seq.md`,
# `summary.json`, per run `*_metrics.json`, val/test predictions, weights `*_state.pt` and
# logs, `ensemble_{val,test}_predictions.parquet` (same app_ids as notebook 1, so the
# validation file can be used to blend with LightGBM without touching the test).

# %%
write_report(final=True)
archive = shutil.make_archive("/kaggle/working/alune_alfa_sequence_output", "zip", OUT)
print(archive, f"{os.path.getsize(archive) / 1e6:.1f} MB")
