"""One task's Home Assistant and browser, which the model reaches through ``browse``.

It writes the port that it listens on to ``port`` when it is ready, each
command to ``commands.jsonl``, and how it went to ``result.json`` when the
model is done and ``run`` closes its standard input.
"""

from contextlib import suppress
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import re
import sys
import threading
from typing import override
from unittest.mock import patch

from homeassistant.config_entries import SOURCE_USER
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Locator, Page, sync_playwright

from custom_components.hafo.const import CONF_FORECAST_TYPE, DOMAIN
from custom_components.hafo.frontend import async_register_frontend
from tools.live_hass import LiveHomeAssistant, live_home_assistant

from .tasks import TASKS, Settings, find_problems

ACTION_MS = 4000
SETTLE_MS = 700
REF = re.compile(r"(f\d+)?e\d+")
VIEWPORT = {"width": 1280, "height": 900}


@dataclass
class Session:
    """The browser, and what was done with it."""

    page: Page
    directory: Path
    counts: dict[str, int] = field(default_factory=lambda: {"actions": 0, "refused": 0, "errors_shown": 0})
    outcome: str = "stopped"
    _errors: set[str] = field(default_factory=set)

    def answer(self, command: list[str]) -> str:
        """Do what the model asks for, and return what it then sees."""
        try:
            reply = self._run(command)
        except (PlaywrightError, ValueError) as error:
            self.counts["refused"] += 1
            reply = f"Error: {str(error).splitlines()[0]}"
        if command[:1] not in (["screenshot"], ["done"], ["giveup"]):
            self.page.wait_for_timeout(SETTLE_MS)
            reply = f"{reply}\n\n{self._look()}"
        with (self.directory / "commands.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps({"command": command, "reply": reply}) + "\n")
        return reply

    def _run(self, command: list[str]) -> str:
        page = self.page
        match command:
            case ["look"]:
                return ""
            case ["click", *words] if words:
                self._find(" ".join(words)).click(timeout=ACTION_MS)
            case ["type", ref, *words]:
                page.locator(f"aria-ref={ref}").fill(" ".join(words), timeout=ACTION_MS)
            case ["press", key]:
                page.keyboard.press(key)
            case ["reload"]:
                page.reload()
                page.locator("ha-sidebar").wait_for()
            case ["screenshot"]:
                path = self.directory / "model" / "screenshot.png"
                page.screenshot(path=path)
                return f"Saved {path}"
            case ["done" | "giveup", *words]:
                self.outcome = command[0]
                return f"Noted: {' '.join(words)}"
            case _:
                msg = f"{' '.join(command)!r} is not a command"
                raise ValueError(msg)
        self.counts["actions"] += 1
        return "Done."

    def _find(self, target: str) -> Locator:
        """Return the element with a ref, or else the one that shows a text, as some rows have no ref."""
        if REF.fullmatch(target):
            return self.page.locator(f"aria-ref={target}")
        return self.page.get_by_text(target).filter(visible=True).last

    def _look(self) -> str:
        """Describe the dialog that is open, or else the page, as a screen reader would."""
        dialogs = self.page.get_by_role("alertdialog").or_(self.page.get_by_role("dialog"))
        errors = {alert.inner_text() for alert in self.page.locator("ha-alert[alert-type=error]:visible").all()}
        self.counts["errors_shown"] += len(errors - self._errors)
        self._errors = errors
        return (dialogs.last if dialogs.count() else self.page.locator("body")).aria_snapshot(mode="ai")


def _serve(session: Session) -> None:
    """Answer the model until there is nothing more to come."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            command = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            reply = session.answer(command).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(reply)))
            self.end_headers()
            self.wfile.write(reply)

        @override
        def log_message(self, format: str, *args: object) -> None:
            """Leave the log to the commands."""

    with HTTPServer(("127.0.0.1", 0), Handler) as server:

        def wait_for_end() -> None:
            sys.stdin.read()
            server.shutdown()

        threading.Thread(target=wait_for_end, daemon=True).start()
        ready = session.directory / "port"
        pending = ready.with_suffix(".new")
        pending.write_text(str(server.server_port), encoding="utf-8")
        pending.rename(ready)
        server.serve_forever()


async def _async_add_forecast(live: LiveHomeAssistant, settings: Settings) -> None:
    """Create a forecast the way its form does."""
    # The first form would only ask for a reload
    await async_register_frontend(live.hass)
    flow = live.hass.config_entries.flow
    form = await flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    form = await flow.async_configure(form["flow_id"], {"next_step_id": settings[CONF_FORECAST_TYPE]})
    fields = {name: value for name, value in settings.items() if name != CONF_FORECAST_TYPE}
    await flow.async_configure(form["flow_id"], fields)
    await live.hass.async_block_till_done()


async def _no_download(*_args: object) -> None:
    msg = "there is no internet in the benchmark"
    raise OSError(msg)


def run(name: str, directory: Path) -> None:
    """Hold the session of a task."""
    task = TASKS[name]
    with (
        # Nothing is worth waiting for a large download here, as only the settings count
        patch("custom_components.hafo.downloads._async_download", _no_download),
        live_home_assistant() as live,
        sync_playwright() as playwright,
        playwright.firefox.launch() as browser,
        browser.new_context(viewport=VIEWPORT) as context,  # pyright: ignore[reportArgumentType]
        context.new_page() as page,
    ):
        if task.existing is not None:
            live.run(_async_add_forecast(live, task.existing))
        before = {entry.entry_id for entry in live.hass.config_entries.async_entries(DOMAIN)}
        live.configure(context)
        page.goto(f"{live.url}/config/helpers")
        page.get_by_role("button", name="Create helper").wait_for()
        session = Session(page, directory)
        _serve(session)
        with suppress(PlaywrightError):
            page.screenshot(path=directory / "end.png")
        entries = live.hass.config_entries.async_entries(DOMAIN)
        forecasts = [{**entry.data, **entry.options} for entry in entries]
        replaced = not before <= {entry.entry_id for entry in entries}
        result = {
            "problems": find_problems(task, forecasts, replaced=replaced),
            "outcome": session.outcome,
            **session.counts,
            "forecasts": forecasts,
        }
        (directory / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
