"""Turns every # %% script under notebooks/ into an .ipynb file to import on Kaggle.

Run from the repo root:  python notebooks/build_ipynb.py
The .py files are the source; never edit the generated .ipynb by hand.
"""

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def to_notebook(source: str) -> dict:
    cells = []
    for block in re.split(r"^(?=# %%)", source, flags=re.M):
        if not block.strip():
            continue
        header, _, body = block.partition("\n")
        if header.startswith("# %% [markdown]"):
            text = "\n".join(line[2:] if line.startswith("# ") else line.lstrip("#")
                             for line in body.strip().splitlines())  # fmt: skip
            cells.append({"cell_type": "markdown", "metadata": {}, "source": text})
        else:
            cells.append({"cell_type": "code", "metadata": {}, "execution_count": None,
                          "outputs": [], "source": body.strip("\n")})  # fmt: skip
    return {"cells": cells, "nbformat": 4, "nbformat_minor": 5,
            "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3",
                                        "language": "python"},
                         "language_info": {"name": "python"}}}  # fmt: skip


def main() -> None:
    for script in sorted(HERE.rglob("*.py")):
        text = script.read_text(encoding="utf-8")
        if not text.startswith("# %%"):
            continue  # not a notebook source (this script, helpers)
        nb = to_notebook(text)
        out = script.with_suffix(".ipynb")
        out.write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"{out.relative_to(HERE)}: {len(nb['cells'])} cells")


if __name__ == "__main__":
    main()
