"""Tests for how the documentation of every version ends up in one site."""

import json
from pathlib import Path
import zipfile

from packaging.version import Version
import pytest

from tools.assemble_docs import assemble


@pytest.mark.parametrize(
    ("releases", "listed", "start"),
    [
        pytest.param([], ["main"], "main", id="none"),
        pytest.param(["0.2.0rc1"], ["main", "0.2.0rc1"], "main", id="only-a-prerelease"),
        pytest.param(
            ["0.9.0", "0.10.0", "0.11.0rc1", "0.10.0rc2"],
            ["main", "0.11.0rc1", "0.10.0", "0.10.0rc2", "0.9.0"],
            "0.10.0",
            id="several",
        ),
    ],
)
def test_versions(tmp_path: Path, releases: list[str], listed: list[str], start: str) -> None:
    """Each has a folder, and people start at the newest that isn't a prerelease."""
    built, site = tmp_path / "built", tmp_path / "site"
    built.mkdir()
    (built / "index.html").write_text("main")
    archives = {Version(name): tmp_path / f"docs-v{name}.zip" for name in releases}
    for version, archive in archives.items():
        with zipfile.ZipFile(archive, "w") as file:
            file.writestr("index.html", str(version))

    assemble(built, archives, site)

    versions = json.loads((site / "versions.json").read_text())
    assert [item["version"] for item in versions] == listed
    assert [item["version"] for item in versions if "latest" in item["aliases"]] == ([start] if start != "main" else [])
    assert {name: (site / name / "index.html").read_text() for name in listed} == {name: name for name in listed}
    folder = "main" if start == "main" else "latest"
    assert (site / folder / "index.html").read_text() == start
    for page in ("index.html", "404.html"):
        assert f'location.replace("/{folder}" + location.pathname' in (site / page).read_text()
