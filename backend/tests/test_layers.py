"""A module of alune/ imports only from its own layer or a lower one (ARCHITECTURE.md 5).

KNOWN lists the imports that break the rule today. The test fails on a new one, and also on a
KNOWN entry that no longer exists, so the list only gets shorter.
"""

import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "alune"

# Lowest first. An entry is a module or a package under alune/; the longest match wins, so
# llm.providers sits below the rest of llm.
LAYERS = [
    (
        "base",
        "config clock db models migrations schemas domain errors sanitize observability "
        "concurrency",
    ),
    ("llm gateway", "llm.providers"),
    (
        "business",
        "spending policy wallet records sessions pin personas scam ml demo voice_amount tts "
        "insights",
    ),
    ("agents", "llm"),
    ("use case", "chat actions voice voice_records keepalive"),
    ("http", "main middleware routers"),
]
RANK = {name: rank for rank, (_, names) in enumerate(LAYERS) for name in names.split()}

KNOWN = {
    ("demo.toolbox", "llm.tools"),
    ("ml.toolbox", "llm.tools"),
    ("scam.guard", "llm.tools"),
    ("domain.money", "llm.text"),
    ("spending", "llm.text"),
    ("spending", "llm.agents.router"),
    ("spending", "voice_records"),
}


def _modules() -> dict[str, Path]:
    """Dotted name under alune/ -> file; a package is named after its directory."""
    found = {}
    for path in PACKAGE.rglob("*.py"):
        parts = path.relative_to(PACKAGE).with_suffix("").parts
        name = ".".join(p for p in parts if p != "__init__")
        if name:
            found[name] = path
    return found


def _rank(module: str) -> int | None:
    parts = module.split(".")
    for end in range(len(parts), 0, -1):
        if (name := ".".join(parts[:end])) in RANK:
            return RANK[name]
    return None


def _imports(module: str, path: Path, modules: dict[str, Path]) -> set[str]:
    """The alune modules this file imports, including imports inside functions."""
    package = ["alune", *module.split(".")]
    if path.name != "__init__.py":
        package.pop()
    targets = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            targets |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                prefix = package[: len(package) - node.level + 1]
                base = ".".join([*prefix, base] if base else prefix)
            for alias in node.names:
                # `from alune.llm import untrusted` names a module, `import X` a symbol
                full = f"{base}.{alias.name}"
                targets.add(full if full.removeprefix("alune.") in modules else base)
    return {t.removeprefix("alune.") for t in targets if t.startswith("alune.")}


def test_every_module_has_a_layer() -> None:
    unplaced = sorted(m for m in _modules() if _rank(m) is None)
    assert not unplaced, f"add these to LAYERS and to ARCHITECTURE.md: {unplaced}"


def test_no_module_imports_from_a_higher_layer() -> None:
    modules = _modules()
    upward = set()
    for module, path in modules.items():
        own = _rank(module)
        for target in _imports(module, path, modules):
            other = _rank(target)
            if own is not None and other is not None and other > own:
                upward.add((module, target))
    new = sorted(upward - KNOWN)
    assert not new, f"a lower layer imports a higher one: {new}"
    fixed = sorted(KNOWN - upward)
    assert not fixed, f"fixed, remove from KNOWN and from ARCHITECTURE.md 16: {fixed}"
