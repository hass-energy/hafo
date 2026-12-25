"""Use a page the way a person would, with a screenshot of every step."""

from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
import re

from playwright.sync_api import Locator, Page

THEMES = ("light", "dark")
SETTLE_MS = 10_000

_JS = Path(__file__).parent / "js"
_WAIT_SETTLED = (_JS / "wait_settled.js").read_text(encoding="utf-8")
_CLICK_INDICATOR = (_JS / "click_indicator.js").read_text(encoding="utf-8")
_SET_THEME = (_JS / "set_theme.js").read_text(encoding="utf-8")
_IS_DARK = "() => document.querySelector('home-assistant').hass.selectedTheme?.dark === true"
# What is marked is the nearest of these around the element that is used
_CLICKABLE = (
    "button, [role='button'], [role='option'], [role='combobox'], a, input, "
    "[role='row'], ha-button, ha-icon-button, ha-textfield, ha-list-item, ha-md-list-item, ha-combo-box-item"
)


@dataclass(frozen=True)
class Shot:
    """A screenshot, which there is one of for each theme."""

    file: str
    label: str


@dataclass
class Capture:
    """A page, and the screenshots of it so far."""

    page: Page
    directory: Path
    shots: list[Shot] = field(default_factory=list)
    _paused: bool = False

    @contextmanager
    def paused(self) -> Generator[None]:
        """Don't take screenshots for a while."""
        self._paused = True
        try:
            yield
        finally:
            self._paused = False

    def settle(self) -> None:
        """Wait until the page has finished drawing, with the mouse out of the way so that nothing is highlighted."""
        self.page.mouse.move(-1, -1)
        self.page.evaluate(_WAIT_SETTLED, SETTLE_MS)

    def shoot(self, label: str) -> None:
        """Take a screenshot in each theme, starting with the one that is showing."""
        self.settle()
        if self._paused:
            return
        shot = Shot(f"{len(self.shots) + 1:03d}_{re.sub(r'[^a-z0-9]+', '_', label.lower()).strip('_')}.png", label)
        self.shots.append(shot)
        current = "dark" if self.page.evaluate(_IS_DARK) else "light"
        for theme in sorted(THEMES, key=lambda theme: theme != current):
            if theme != current:
                self.page.evaluate(_SET_THEME, theme == "dark")
                self.settle()
            self.page.screenshot(path=self.directory / theme / shot.file, animations="disabled")

    def point_at(self, element: Locator, label: str) -> None:
        """Take a screenshot with an element marked."""
        element.wait_for()
        self.settle()
        element.scroll_into_view_if_needed()
        element.evaluate(_CLICK_INDICATOR, _CLICKABLE)
        self.shoot(label)
        self.page.evaluate("() => document.getElementById('click-indicator-overlay')?.remove()")

    def click(self, element: Locator, label: str) -> None:
        """Show where to click, and click there."""
        self.point_at(element, label)
        element.click()

    def fill(self, element: Locator, text: str, label: str) -> None:
        """Replace the text in a box, and show it."""
        element.fill(text)
        self.point_at(element, label)
