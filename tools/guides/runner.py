"""Run a walkthrough's blocks in a real Home Assistant, and save a screenshot of every step.

Usage::

    uv run python -m tools.guides.runner docs/walkthroughs/solar.md
"""

from dataclasses import asdict
import json
from pathlib import Path
import shutil
import sys

from playwright.sync_api import sync_playwright

from tools.live_hass import live_home_assistant

from .blocks import MANIFEST, read_blocks
from .capture import THEMES, Capture
from .steps import Steps

VIEWPORT = {"width": 1280, "height": 800}
TIMEOUT_MS = 5000


def run_guide(guide: Path, *, headless: bool = True) -> int:
    """Run a walkthrough, and return how many steps were shown.

    The screenshots go in a folder next to the page with the page's name,
    which is also where its URL looks for them.
    """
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
