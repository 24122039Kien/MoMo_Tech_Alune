"""Xuất OpenAPI của backend ra web/lib/openapi.json để Frontend sinh type.

Chạy trong thư mục backend/:  python scripts/export_openapi.py [đường_dẫn_ra]
"""

import json
import sys
from pathlib import Path

from alune.main import app

DEFAULT_OUT = Path(__file__).resolve().parents[2] / "web" / "lib" / "openapi.json"


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    out.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n"
    out.write_text(content, encoding="utf-8", newline="\n")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
