"""Run a real Home Assistant with a web server and HAFO, for a browser to use.

It runs in this process, in a thread with an event loop of its own, so the
code that drives the browser can look inside of it as well.
"""

import asyncio
from collections.abc import Coroutine, Generator
from contextlib import ExitStack, closing, contextmanager
from dataclasses import dataclass, field
from datetime import datetime
import json
from pathlib import Path
import socket
import sqlite3
import tempfile
import threading
from unittest.mock import patch

import freezegun
from freezegun import freeze_time
from homeassistant import loader
from homeassistant.auth import auth_manager_from_config
from homeassistant.components import http
from homeassistant.config_entries import ConfigEntries
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import (
    area_registry,
    category_registry,
    device_registry,
    entity,
    entity_registry,
    floor_registry,
    issue_registry,
    label_registry,
    restore_state,
    translation,
)
from homeassistant.helpers.recorder import async_initialize_recorder
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from playwright.sync_api import BrowserContext
from pytest_homeassistant_custom_component import patch_time

from tools.demo_home import CURRENCY, NOW, TIME_ZONE, async_add_demo_home

PROJECT_ROOT = Path(__file__).parent.parent
START_SECONDS = 60
STOP_SECONDS = 15


@dataclass
class LiveHomeAssistant:
    """A running Home Assistant, used from outside of its thread."""

    port: int
    hass: HomeAssistant = field(init=False)
    loop: asyncio.AbstractEventLoop = field(default_factory=asyncio.new_event_loop)
    _ready: threading.Event = field(default_factory=threading.Event)
    _stopping: asyncio.Event = field(default_factory=asyncio.Event)
    _error: BaseException | None = None

    @property
    def url(self) -> str:
        """Return where its web pages are."""
        return f"http://127.0.0.1:{self.port}"

    def run[T](self, task: Coroutine[object, object, T], timeout: float = 30) -> T:
        """Run something in Home Assistant's event loop, and return its result."""
        return asyncio.run_coroutine_threadsafe(task, self.loop).result(timeout)

    def settle(self) -> None:
        """Wait until Home Assistant has nothing left to do."""
        self.run(self.hass.async_block_till_done(wait_background_tasks=True))

    def configure(self, context: BrowserContext) -> None:
        """Give a browser the same time as Home Assistant, and have it show all of Home Assistant's texts."""
        context.clock.set_fixed_time(dt_util.utcnow())
        context.add_init_script(path=Path(__file__).with_name("ordered_timers.js"))

    @contextmanager
    def running(self, config: Path) -> Generator[None]:
        """Run Home Assistant for as long as the context lasts."""
        thread = threading.Thread(target=self._run, args=(config,), daemon=True)
        thread.start()
        try:
            if not self._ready.wait(START_SECONDS):
                msg = f"Home Assistant didn't start within {START_SECONDS} seconds"
                raise TimeoutError(msg)
            if self._error is not None:
                raise self._error
            yield
        finally:
            if thread.is_alive():
                self.loop.call_soon_threadsafe(self._stopping.set)
            thread.join(STOP_SECONDS)

    def _run(self, config: Path) -> None:
        async def run() -> None:
            self.hass = await _async_start(config, self.port)
            self._ready.set()
            await self._stopping.wait()
            await self.hass.async_block_till_done(wait_background_tasks=True)
            await self.hass.async_stop(force=True)

        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(run())
            self.loop.run_until_complete(self.loop.shutdown_asyncgens())
            self.loop.run_until_complete(self.loop.shutdown_default_executor())
        except BaseException as error:
            self._error = error
            self._ready.set()
        finally:
            self.loop.close()


@contextmanager
def live_home_assistant() -> Generator[LiveHomeAssistant]:
    """Run Home Assistant in the demo home, with HAFO installed but no forecasts yet.

    Its clock stands still, so everything it shows is the same however long
    that takes. Timers and timeouts still run.
    """
    with (
        _frozen_clock(NOW),
        # Out of reach of the network, which the setting for it is deprecated for
        patch.object(http, "_DEFAULT_BIND", ["127.0.0.1"]),
        tempfile.TemporaryDirectory(prefix="hafo_live_") as directory,
    ):
        config = Path(directory)
        (config / "custom_components").mkdir()
        (config / "custom_components" / "hafo").symlink_to(PROJECT_ROOT / "custom_components" / "hafo")
        live = LiveHomeAssistant(_free_port())
        with live.running(config):
            yield live


async def _async_start(config: Path, port: int) -> HomeAssistant:
    """Start Home Assistant the way its own startup does, without the parts that need the internet."""
    storage = config / ".storage"
    storage.mkdir()
    onboarded = {"done": ["user", "core_config", "analytics", "integration"]}
    (storage / "onboarding").write_text(
        json.dumps({"version": 4, "minor_version": 1, "key": "onboarding", "data": onboarded})
    )

    hass = HomeAssistant(str(config))
    hass.config.location_name = "Demo home"
    hass.config.currency = CURRENCY
    hass.config.skip_pip = True
    await hass.config.async_set_time_zone(TIME_ZONE)

    loader.async_setup(hass)
    entity.async_setup(hass)
    translation.async_setup(hass)
    hass.config_entries = ConfigEntries(hass, {})
    for registry in (
        area_registry,
        category_registry,
        device_registry,
        entity_registry,
        floor_registry,
        issue_registry,
        label_registry,
        restore_state,
    ):
        await registry.async_load(hass)
    await hass.config_entries.async_initialize()
    await _async_add_user(hass)

    async_initialize_recorder(hass)
    components: dict[str, dict[str, object]] = {
        "http": {"server_port": port},
        "frontend": {},
        "config": {},
        "recorder": {"commit_interval": 1},
        "history": {},
    }
    for name, settings in components.items():
        if not await async_setup_component(hass, name, {name: settings}):
            msg = f"{name} failed to set up"
            raise RuntimeError(msg)

    hass.set_state(CoreState.running)
    hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await hass.async_block_till_done()
    # Under pytest the web server doesn't start along with Home Assistant
    if hass.http.site is None:
        await hass.http.start()
    await async_add_demo_home(hass)
    return hass


async def _async_add_user(hass: HomeAssistant) -> None:
    """Add the one user, who is logged in without a password when connecting from this computer."""
    networks = ["127.0.0.1/32", "::1/128"]
    providers: list[dict[str, object]] = [
        {"type": "trusted_networks", "trusted_networks": networks, "allow_bypass_login": True}
    ]
    hass.auth = await auth_manager_from_config(hass, provider_configs=providers, module_configs=[])
    await hass.auth.async_create_user(name="Alex", group_ids=["system-admin"])


def _free_port() -> int:
    """Return a port that nothing uses."""
    with closing(socket.socket()) as free:
        free.bind(("127.0.0.1", 0))
        return free.getsockname()[1]


@contextmanager
def _frozen_clock(now: datetime) -> Generator[None]:
    """Stop the clock, but not that of the event loop.

    Home Assistant can't store the dates freezegun makes, so they are replaced
    by those that its own tests use.
    """
    sqlite3.register_adapter(patch_time.HAFakeDatetime, lambda value: value.isoformat(" "))
    with ExitStack() as stack:
        for name, replacement in (
            ("FakeDate", patch_time.HAFakeDate),
            ("FakeDatetime", patch_time.HAFakeDatetime),
            ("datetime_to_fakedatetime", patch_time.ha_datetime_to_fakedatetime),
        ):
            stack.enter_context(patch.object(freezegun.api, name, replacement))
        stack.enter_context(freeze_time(now, real_asyncio=True))
        yield
