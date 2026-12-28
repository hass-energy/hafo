"""What the blocks of a walkthrough can do.

The words on the screen are taken from HAFO's translations, so a walkthrough
names a setting the same way the code does.
"""

from collections.abc import Sequence
from dataclasses import dataclass
import json
import re
from typing import TypedDict, Unpack

from playwright.sync_api import Locator, Page

from custom_components.hafo.const import CONF_FORECAST_DAYS, CONF_HIGHEST, CONF_HISTORY_DAYS, CONF_LOWEST, DOMAIN
from custom_components.hafo.forecasters.limits import Limits
from custom_components.hafo.settings import Settings
from tools.live_hass import PROJECT_ROOT, LiveHomeAssistant

from .capture import Capture

_INTEGRATION = PROJECT_ROOT / "custom_components" / DOMAIN
_NAME: str = json.loads((_INTEGRATION / "manifest.json").read_text(encoding="utf-8"))["name"]
_ENGLISH = json.loads((_INTEGRATION / "translations" / "en.json").read_text(encoding="utf-8"))
_STEPS = _ENGLISH["config"]["step"]
_FORM = _STEPS["settings"]
_CHANGE = _ENGLISH["options"]["step"]["init"]["menu_options"]
_ADVANCED = _FORM["sections"]["advanced"]
_INPUT = _ENGLISH["selector"]["inputs"]["options"]
_LIMIT_CHOICES = _ENGLISH["selector"]["limit"]["choices"]

# How long a slow computer can take to make a forecast
FORECAST_MS = 30_000

type Limit = float | str


class Filled(TypedDict, total=False):
    """What to fill in the form with."""

    outputs: Sequence[str]
    inputs: Sequence[Sequence[str]]
    history_days: int
    forecast_days: int
    lowest: Limit
    highest: Limit


@dataclass
class Steps:
    """The steps of a walkthrough, in a running Home Assistant."""

    live: LiveHomeAssistant
    capture: Capture

    @property
    def page(self) -> Page:
        """Return the browser's page."""
        return self.capture.page

    def start(self) -> None:
        """Open Home Assistant, past the reload that HAFO asks for the first time."""
        self._open_home()
        with self.capture.paused():
            self._open_helpers()
            self._choose_integration()
            self._dialog.get_by_text(_ENGLISH["config"]["abort"]["reload_page"]).wait_for()
        self._open_home()

    def add_forecast(self, forecaster: str, **settings: Unpack[Filled]) -> None:
        """Create a forecast. Outputs and inputs are equations of the names of entities.

        The first equation of an input is for the past, and the others are for the next days.
        """
        self._open_helpers()
        self._choose_forecaster(forecaster)
        self._fill_form(settings)
        self._submit()

    def change_forecast(self, name: str, **settings: Unpack[Filled]) -> None:
        """Change the settings of a forecast."""
        self._open_forecast(name)
        self.capture.click(self._dialog.get_by_role("button", name="Settings"), "Open its settings")
        self.capture.click(self._dialog.get_by_text(f"{_NAME} options"), "Open the options")
        self.capture.click(self._dialog.get_by_text(_CHANGE["settings"], exact=True).last, "Change the settings")
        self._button("Submit").wait_for()
        self.capture.shoot("Its current settings")
        self._fill_form(settings)
        self._submit()
        self._close_dialogs()

    def show_forecast(self, name: str) -> None:
        """Show the sensor of a forecast."""
        self._open_forecast(name)
        self.capture.shoot(f"{name} Forecast")
        self._close_dialogs()

    def check_forecast(self, name: str, **settings: Unpack[Filled]) -> None:
        """Fail unless a forecast has these settings, and its sensor stays within its limits."""
        entry = next(entry for entry in self.live.hass.config_entries.async_entries(DOMAIN) if entry.title == name)
        stored = Settings(**{**entry.data, **entry.options})
        found = {key: {**stored, **stored["advanced"]}.get(key) for key in settings}
        assert found == settings, f"{name} has {found} rather than {settings}"
        limits = Limits.from_settings(stored)
        sensor = f"sensor.{re.sub(r'[^a-z0-9]+', '_', name.lower())}_forecast"
        state = self.live.hass.states.get(sensor)
        assert state is not None, f"There is no {sensor}"
        points = state.attributes["forecast"]
        assert points, f"{sensor} has no forecast"
        for point in points:
            assert limits.lowest is None or point["value"] >= limits.lowest, point
            assert limits.highest is None or point["value"] <= limits.highest, point

    @property
    def _dialog(self) -> Locator:
        return self.page.locator("ha-dialog[open]").last

    def _button(self, name: str) -> Locator:
        return self._dialog.get_by_role("button", name=name, exact=True)

    def _submit(self) -> None:
        self.capture.click(self._button("Submit"), "Submit")
        # The form stays open until the first forecast is made
        self._button("Finish").wait_for(timeout=FORECAST_MS)
        self.capture.click(self._button("Finish"), "Finish")
        self.live.settle()

    def _open_home(self) -> None:
        self.page.goto(self.live.url)
        self.page.locator("ha-sidebar").wait_for()
        # Until its first dashboard is open, Home Assistant goes there whatever is clicked
        self.page.wait_for_url("**/lovelace/*")

    def _open_helpers(self) -> None:
        if self.page.url.endswith("/config/helpers"):
            return
        self.capture.click(self.page.locator("ha-sidebar").get_by_text("Settings"), "Open the settings")
        self.capture.click(self.page.get_by_text("Devices & services", exact=True), "Open devices & services")
        self.capture.click(self.page.get_by_role("tab", name="Helpers"), "Open the helpers")
        self.page.wait_for_url("**/config/helpers")

    def _choose_integration(self) -> None:
        self.capture.click(self.page.get_by_role("button", name="Create helper"), "Create a helper")
        self.capture.click(self._dialog.get_by_role("option", name=_NAME), f"Choose {_NAME}")

    def _choose_forecaster(self, forecaster: str) -> None:
        self._choose_integration()
        name = _STEPS["user"]["menu_options"][forecaster]
        self.capture.click(self._dialog.get_by_text(name, exact=True), f"Choose {name}")
        self._button("Submit").wait_for()

    def _open_forecast(self, name: str) -> None:
        self._open_helpers()
        self.capture.click(self.page.get_by_text(f"{name} Forecast", exact=True), f"Open {name} Forecast")
        self._dialog.get_by_role("button", name="Settings").wait_for()

    def _close_dialogs(self) -> None:
        # The dialog behind the form is still open, and shows its sensor's settings
        self.page.goto(f"{self.live.url}/config/helpers")
        self.page.locator("ha-sidebar").wait_for()

    def _fill_form(self, settings: Filled) -> None:
        for number, equation in enumerate(settings.get("outputs", ()), start=1):
            self._write_equation(f"{_FORM['data']['outputs']} {number}", equation)
        for number, sources in enumerate(settings.get("inputs", ()), start=1):
            label = f"{_FORM['data']['inputs']} {number}"
            past, *forecasts = sources
            self._write_equation(_INPUT["past_box"].format(name=label), past)
            box = _INPUT["next_box"].format(name=label)
            for position, equation in enumerate(forecasts, start=1):
                if position > 1:
                    self.capture.click(self._button(_INPUT["add"].format(name=box)), "Add another forecast")
                name = box if position == 1 else _INPUT["source"].format(name=box, number=position)
                self._write_equation(name, equation)
        for name in (CONF_HISTORY_DAYS, CONF_FORECAST_DAYS):
            if (days := settings.get(name)) is not None:
                box = self._dialog.get_by_role("spinbutton", name=_FORM["data"][name])
                self.capture.fill(box, str(days), _FORM["data"][name])
        limits = {name: settings.get(name) for name in (CONF_LOWEST, CONF_HIGHEST)}
        if any(limit is not None for limit in limits.values()):
            section = self._dialog.get_by_role("button", name=_ADVANCED["name"])
            if section.get_attribute("aria-expanded") != "true":
                self.capture.click(section, "Open the advanced settings")
        for name, limit in limits.items():
            if limit is not None:
                self._choose_limit(_ADVANCED["data"][name], limit)

    def _write_equation(self, label: str, equation: str) -> None:
        """Type the start of each entity's name, and pick it from the list."""
        box = self._dialog.get_by_role("combobox", name=label, exact=True)
        written = ""
        for part in re.split(r"( [-+*/] )", equation):
            box.press_sequentially(part)
            written += part
            if not part.strip(" +-*/"):
                continue
            option = box.page.get_by_role("option").filter(has=self.page.get_by_text(part, exact=True)).first
            self.capture.click(option, f"Pick {part}")
        self.capture.shoot(written)

    def _choose_limit(self, name: str, limit: Limit) -> None:
        field = self._dialog.locator("ha-selector-choose").filter(has_text=name)
        if isinstance(limit, str):
            self.capture.click(
                field.get_by_role("button", name=_LIMIT_CHOICES[limit]), f"{name}: {_LIMIT_CHOICES[limit]}"
            )
            return
        self.capture.click(field.get_by_role("button", name=_LIMIT_CHOICES["number"]), f"{name}: a number")
        self.capture.fill(field.get_by_role("spinbutton"), f"{limit:g}", f"{name}: {limit:g}")
