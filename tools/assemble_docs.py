"""Put the documentation of main and of every release into one site.

Each release has its documentation attached as ``docs-<tag>.zip``. The site has
a folder for each version, so that people can read about the one they have::

    main/           what was just built
    0.2.0rc1/       from the release
    0.1.1/          from the release
    latest/         a copy of the newest release that isn't a prerelease
    versions.json   what the menu of versions lists
    index.html      goes to latest/
    404.html        goes to the same page in latest/, for links without a version

It needs the GitHub CLI, and the main documentation to be built already::

    uv run python -m tools.assemble_docs hass-energy/hafo site public
"""

import argparse
from collections.abc import Mapping
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import zipfile

from packaging.version import Version

MAIN = "main"
LATEST = "latest"

# The tags of releases that have their documentation, for jq
_WITH_DOCS = r"""
    .[] | select(.draft | not) | .tag_name as $tag | select(any(.assets[]; .name == "docs-\($tag).zip")) | $tag
"""

_REDIRECT = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>HAFO Documentation</title>
  <script>
    const versions = %s;
    if (!versions.includes(location.pathname.split("/")[1])) {
      location.replace("/%s" + location.pathname + location.search + location.hash);
    }
  </script>
</head>
<body>
  <p>There is no such page. Go to the <a href="/%s/">start of the documentation</a>.</p>
</body>
</html>
"""


def assemble(main: Path, releases: Mapping[Version, Path], site: Path) -> None:
    """Write the site from the documentation of main, and the archives with that of releases."""
    shutil.copytree(main, site / MAIN)
    for version, archive in releases.items():
        with zipfile.ZipFile(archive) as file:
            file.extractall(site / str(version))
    listed = [{"version": MAIN, "title": MAIN, "aliases": list[str]()}]
    listed += [
        {"version": str(version), "title": str(version), "aliases": list[str]()}
        for version in sorted(releases, reverse=True)
    ]
    folders, start = [MAIN, *map(str, releases)], MAIN
    if stable := [version for version in releases if not version.is_prerelease]:
        newest, start = str(max(stable)), LATEST
        shutil.copytree(site / newest, site / LATEST)
        folders.append(LATEST)
        next(item for item in listed if item["version"] == newest)["aliases"] = [LATEST]
    (site / "versions.json").write_text(json.dumps(listed, indent=2), encoding="utf-8")
    redirect = _REDIRECT % (json.dumps(folders), start, start)
    for name in ("index.html", "404.html"):
        (site / name).write_text(redirect, encoding="utf-8")


def download(repository: str, folder: Path) -> dict[Version, Path]:
    """Download the documentation of every release that has some."""
    listing = ["gh", "api", "--paginate", f"repos/{repository}/releases", "--jq", _WITH_DOCS]
    tags = subprocess.run(listing, check=True, stdout=subprocess.PIPE, text=True).stdout.split()  # noqa: S603 (gh is trusted)
    archives = {Version(tag): folder / f"docs-{tag}.zip" for tag in tags}
    for tag, archive in zip(tags, archives.values(), strict=True):
        fetch = ["gh", "release", "download", tag, "-R", repository, "-p", archive.name, "-D", str(folder)]
        subprocess.run(fetch, check=True)  # noqa: S603 (gh is trusted, and so are the tags of our releases)
    return archives


def main() -> None:
    """Assemble the site."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("repository", help="where the releases are, as owner/name")
    parser.add_argument("main", type=Path, help="the documentation that was built from main")
    parser.add_argument("site", type=Path, help="where to write the site, which must not exist yet")
    options = parser.parse_args()
    with TemporaryDirectory() as folder:
        releases = download(options.repository, Path(folder))
        assemble(options.main, releases, options.site)
    print(f"{options.site} has {', '.join([MAIN, *map(str, releases)])}")


if __name__ == "__main__":
    main()
