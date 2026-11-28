"""Run the training notebooks on Kaggle from this machine, through the Kaggle API.

Needs the Kaggle CLI (pip install kaggle) and an API token in ~/.kaggle/kaggle.json
(Kaggle -> Settings -> API -> Create New Token). The token never goes into the repo.

    python notebooks/kaggle_push.py push taiwan scam_classic      # start runs
    python notebooks/kaggle_push.py push alfa_lgbm --smoke        # 2 shards first
    python notebooks/kaggle_push.py status                        # every notebook
    python notebooks/kaggle_push.py output taiwan                 # download results

Each push creates a new version of the notebook on the Kaggle account; Kaggle runs it on
its machines (internet on, GPU when the notebook needs one) and keeps the output.
Outputs are downloaded to notebooks/_runs/<name>/ (ignored by git).
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_ipynb import to_notebook  # noqa: E402

HERE = Path(__file__).resolve().parent
USER = "tranngocthanhtu"
KAGGLE = str(Path(sys.executable).with_name("kaggle"))

NOTEBOOKS = {  # name: (source, kernel slug, title, gpu)
    "alfa_lgbm": ("alfa_credit/alfa_lgbm.py", "alfa-lgbm", "alfa_lgbm", False),
    "alfa_sequence": ("alfa_credit/alfa_sequence.py", "alfa-sequence-new", "alfa_sequence", True),
    "taiwan": ("taiwan_credit/taiwan_credit.py", "alune-taiwan-credit", "Alune Taiwan credit", False),
    "scam_classic": ("scam_sms/scam_sms_classic.py", "alune-scam-sms-classic", "Alune scam SMS classic", False),
    "scam_phobert": ("scam_sms/scam_sms_phobert.py", "alune-scam-sms-phobert", "Alune scam SMS PhoBERT", True),
}


def kaggle(*args: str) -> str:
    result = subprocess.run([KAGGLE, *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (result.stdout + result.stderr).strip()


def push(name: str, smoke: bool | None) -> None:
    source, slug, title, gpu = NOTEBOOKS[name]
    text = (HERE / source).read_text(encoding="utf-8")
    if smoke is not None and re.search(r"^SMOKE = (True|False)", text, re.M):
        text = re.sub(r"^SMOKE = (True|False)", f"SMOKE = {smoke}", text, count=1, flags=re.M)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / f"{slug}.ipynb").write_text(json.dumps(to_notebook(text), ensure_ascii=False), encoding="utf-8")
        meta = {"id": f"{USER}/{slug}", "title": title, "code_file": f"{slug}.ipynb", "language": "python",
                "kernel_type": "notebook", "is_private": True, "enable_gpu": gpu, "enable_tpu": False,
                "enable_internet": True, "dataset_sources": [], "competition_sources": [], "kernel_sources": []}  # fmt: skip
        if gpu:
            meta["machine_shape"] = "NvidiaTeslaT4"
        (folder / "kernel-metadata.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
        print(f"== {name} ({'GPU' if gpu else 'CPU'}{', SMOKE' if smoke else ''})")
        print(kaggle("kernels", "push", "-p", str(folder)))


def status(name: str) -> None:
    print(f"{name:14s}", kaggle("kernels", "status", f"{USER}/{NOTEBOOKS[name][1]}"))


def output(name: str) -> None:
    dest = HERE / "_runs" / name
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    print(kaggle("kernels", "output", f"{USER}/{NOTEBOOKS[name][1]}", "-p", str(dest)))
    print(f"-> {dest}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["push", "status", "output"])
    parser.add_argument("names", nargs="*", help=f"any of {list(NOTEBOOKS)}; default all for status")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--smoke", action="store_true", help="set SMOKE = True")
    mode.add_argument("--full", action="store_true", help="set SMOKE = False")
    args = parser.parse_args()
    names = args.names or (list(NOTEBOOKS) if args.action == "status" else [])
    if not names:
        parser.error("name at least one notebook")
    smoke = True if args.smoke else False if args.full else None
    for name in names:
        {"push": lambda n: push(n, smoke), "status": status, "output": output}[args.action](name)


if __name__ == "__main__":
    main()
