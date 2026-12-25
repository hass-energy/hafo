"""Run a walkthrough's blocks in a real Home Assistant, and save a screenshot of every step.

Usage::

    uv run python -m tools.guides.runner docs/walkthroughs/solar.md
"""

from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import shutil
import sys
from urllib.request import urlopen

from homeassistant.core import HomeAssistant
from playwright.sync_api import sync_playwright

from custom_components.hafo.downloads import download_folder
from custom_components.hafo.forecasters import FORECASTERS
from tools.live_hass import PROJECT_ROOT, live_home_assistant

from .blocks import MANIFEST, read_blocks
from .capture import THEMES, Capture
from .steps import Steps

VIEWPORT = {"width": 1280, "height": 800}
TIMEOUT_MS = 5000
DOWNLOADS = PROJECT_ROOT / ".cache" / "hafo"
DOWNLOAD_SECONDS = 60


def fetch_downloads() -> None:
    """Download the files that forecasters need, which are kept for the next time.

    HAFO would do this in the background, and its forecast could then still be
    missing from the screenshots.
    """
    DOWNLOADS.mkdir(parents=True, exist_ok=True)
    for forecaster in FORECASTERS.values():
        if (download := forecaster.download) is None or (path := DOWNLOADS / download.name).exists():
            continue
        with urlopen(download.url, timeout=DOWNLOAD_SECONDS) as response:  # noqa: S310 (it is a constant)
            content = response.read()
        if hashlib.sha256(content).hexdigest() != download.sha256:
            msg = f"{download.url} is not the file it should be"
            raise ValueError(msg)
        partial = path.with_suffix(".partial")
        partial.write_bytes(content)
        partial.replace(path)


def _provide_downloads(hass: HomeAssistant) -> None:
    folder = download_folder(hass)
    folder.mkdir(parents=True)
    for file in DOWNLOADS.iterdir():
        (folder / file.name).symlink_to(file)


def run_guide(guide: Path, *, headless: bool = True) -> int:
    """Run a walkthrough, and return how many steps were shown.

    The screenshots go in a folder next to the page with the page's name,
    which is also where its URL looks for them.
    """
    fetch_downloads()
    directory = guide.with_suffix("")
    shutil.rmtree(directory, ignore_errors=True)
    for theme in THEMES:
        (directory / theme).mkdir(parents=True)

    shots: dict[str, list[dict[str, str]]] = {}
    with (
        live_home_assistant() as live,
        sync_playwright() as playwright,
        playwright.firefox.launch(headless=headless) as browser,
        browser.new_context(viewport=VIEWPORT, reduced_motion="reduce") as context,  # pyright: ignore[reportArgumentType]
        context.new_page() as page,
    ):
        _provide_downloads(live.hass)
        live.configure(context)
        page.set_default_timeout(TIMEOUT_MS)
        capture = Capture(page, directory)
        steps = Steps(live, capture)
        names = {name: getattr(steps, name) for name in dir(steps) if not name.startswith("_")}
        try:
            steps.start()
            for block in read_blocks(guide.read_text(encoding="utf-8")):
                before = len(capture.shots)
                exec(compile(block.source, f"<{guide.name}>", "exec"), names)  # noqa: S102 (this is what a guide is)
                shots[block.key] = [asdict(shot) for shot in capture.shots[before:]]
        except Exception:
            page.screenshot(path=directory / "error.png")
            raise
    (directory / MANIFEST).write_text(json.dumps({**VIEWPORT, "blocks": shots}, indent=2) + "\n", encoding="utf-8")
    return len(capture.shots)


if __name__ == "__main__":
    for argument in sys.argv[1:]:
        print(f"{argument}: {run_guide(Path(argument))} steps")
