"""Writes backend/data/personas.json: the demo personas An, Bình, Chi (TU-03).

Run from backend/:  python scripts/build_personas.py
The data is generated with fixed seeds, so the file only changes when the code does;
tests/test_personas.py fails if the committed file is out of date.
"""

import json
from pathlib import Path

from alune.ml.datagen.personas import export

OUT = Path(__file__).resolve().parents[1] / "data" / "personas.json"


def render() -> str:
    return json.dumps(export(), ensure_ascii=False, indent=1) + "\n"


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(render(), encoding="utf-8", newline="\n")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
