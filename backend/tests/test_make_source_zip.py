"""The submission zip refuses secrets (scripts/make_source_zip.py)."""

import pytest

from scripts.make_source_zip import problems


def check(files: dict[str, str]) -> list[str]:
    return problems(list(files), lambda name: files[name].encode())


def test_ordinary_source_passes() -> None:
    assert not check(
        {
            "alune/backend/alune/main.py": "app = FastAPI()",
            "alune/.env.example": "GEMINI_API_KEY_1=\nADMIN_KEY=change-me",
            "alune/web/lib/api.ts": "export const x = 1;",
        }
    )


@pytest.mark.parametrize(
    "name",
    [
        "alune/backend/.env",
        "alune/.env.local",
        "alune/kaggle.json",
        "alune/CLAUDE.md",
        "alune/.claude/settings.local.json",
        "alune/backend/alune.db",
        "alune/backend/data/raw/taiwan.csv",
        "alune/submission/demo.mp4",
    ],
)
def test_forbidden_files_are_refused(name) -> None:
    assert check({name: ""}) == [f"forbidden file: {name}"]


@pytest.mark.parametrize(
    "secret",
    [
        "AIza" + "x" * 35,
        "sk-ant-" + "a" * 30,
        "gsk_" + "b" * 44,
        "-----BEGIN RSA " + "PRIVATE KEY-----",
    ],
)
def test_a_key_inside_a_text_file_is_refused(secret) -> None:
    found = check({"alune/backend/alune/config.py": f'KEY = "{secret}"'})
    assert len(found) == 1 and "config.py" in found[0]
    assert secret[8:] not in found[0]  # the message never prints the whole key
