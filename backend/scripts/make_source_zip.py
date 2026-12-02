"""
The source .zip to submit (plan.md: "Mã nguồn: .zip toàn bộ source"), from a commit, checked.

    python scripts/make_source_zip.py                 # HEAD -> ../submission/alune_source_<sha>.zip
    python scripts/make_source_zip.py --ref origin/main

It packs what git tracks at that commit (`git archive`), so untracked and ignored files
(.env, kaggle.json, backend/data/raw/, *.db, videos, CLAUDE.md, .claude/) are never in it.
Then it opens the zip and refuses it (exit 1, file deleted) when a path or a text file
still looks like a secret: a defence in case one was committed by mistake.

Run it on the commit that is deployed, after the last merge (before 18:00 03/12).
"""

import argparse
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

FORBIDDEN_PATHS = [
    re.compile(p)
    for p in (
        r"(^|/)\.env(\.[^/]*)?$",
        r"(^|/)kaggle\.json$",
        r"(^|/)CLAUDE\.md$",
        r"(^|/)\.claude/",
        r"\.db$",
        r"\.sqlite3?$",
        r"(^|/)backend/data/raw/",
        r"\.(mp4|mov|mkv|avi)$",
        r"\.(pem|key|p12)$",
    )
]
ALLOWED_PATHS = [re.compile(r"(^|/)\.env\.example$")]
# Key formats of the providers in llm_providers.yaml, and a private key block
SECRET_TEXT = re.compile(
    r"AIza[0-9A-Za-z_\-]{35}"
    r"|sk-ant-[0-9A-Za-z_\-]{20,}"
    r"|sk-(?:proj-)?[0-9A-Za-z]{32,}"
    r"|gsk_[0-9A-Za-z]{40,}"
    r"|lsv2_[0-9a-z_]{30,}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
)
TEXT_SUFFIXES = {
    ".py", ".ts", ".tsx", ".js", ".mjs", ".json", ".md", ".yaml", ".yml", ".toml", ".txt",
    ".cfg", ".ini", ".env", ".example", ".html", ".css", ".ipynb", ".sh", ".ps1",
}  # fmt: skip


def problems(names: list[str], read) -> list[str]:  # type: ignore[no-untyped-def]
    """Why this archive must not be submitted; `read(name)` returns a member's bytes."""
    found = []
    for name in names:
        if any(p.search(name) for p in ALLOWED_PATHS):
            continue
        if any(p.search(name) for p in FORBIDDEN_PATHS):
            found.append(f"forbidden file: {name}")
            continue
        if Path(name).suffix.lower() in TEXT_SUFFIXES or Path(name).name.startswith(".env"):
            text = read(name).decode("utf-8", errors="ignore")
            if m := SECRET_TEXT.search(text):
                found.append(f"looks like a key in {name}: {m.group(0)[:8]}…")
    return found


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Pack and check the source .zip to submit")
    parser.add_argument("--ref", default="HEAD", help="the commit to pack (default HEAD)")
    parser.add_argument("--out", type=Path, default=None, help="where to write the .zip")
    args = parser.parse_args()

    sha = git("rev-parse", "--short", args.ref)
    out = args.out or ROOT / "submission" / f"alune_source_{sha}.zip"
    if git("status", "--porcelain", "--untracked-files=no"):
        print("note: uncommitted changes are NOT in the zip (it packs the commit only)")
    git("archive", "--format=zip", "--prefix=alune/", "-o", str(out), args.ref)

    with zipfile.ZipFile(out) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        found = problems(names, z.read)
    if found:
        out.unlink()
        print("REFUSED, the zip was deleted:")
        print("\n".join(f"  - {p}" for p in found))
        return 1
    size_mb = out.stat().st_size / 1_000_000
    print(f"ok: {out} ({len(names)} files, {size_mb:.1f} MB) from {args.ref} @ {sha}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
