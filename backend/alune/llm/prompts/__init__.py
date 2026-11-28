"""System prompts, one Markdown file per agent. The first line holds its version."""

from functools import lru_cache
from pathlib import Path

_DIR = Path(__file__).resolve().parent


@lru_cache
def load_prompt(name: str) -> str:
    return (_DIR / f"{name}.md").read_text(encoding="utf-8").strip()


def prompt_version(name: str) -> str:
    """'router v1' from the '<!-- router v1 -->' first line, for logs and eval reports."""
    first = load_prompt(name).splitlines()[0]
    return first.removeprefix("<!--").removesuffix("-->").strip()
