"""Tests for what the forecasters import."""

import ast
from pathlib import Path
import sys

import pytest

from custom_components.hafo import forecasters

FOLDER = Path(forecasters.__file__).parent
# What they share with the rest of HAFO
SHARED = {f"{forecasters.__name__.removesuffix('forecasters')}{name}" for name in ("calendar", "const", "settings")}


def _imports(source: str) -> set[str]:
    """Return the modules that code imports, without those of its own package."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level != 1:
            found.add("." * node.level + (node.module or ""))
    return found


@pytest.mark.parametrize("path", sorted(FOLDER.rglob("*.py")), ids=lambda path: path.stem)
def test_forecasters_only_need_arrays(path: Path) -> None:
    """They import nothing of Home Assistant, so that they work on arrays only and can be tried out on their own."""
    others = {name for name in _imports(path.read_text(encoding="utf-8")) if name not in SHARED}
    assert {name for name in others if name.split(".")[0] not in {"numpy", *sys.stdlib_module_names}} == set()
