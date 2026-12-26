"""Tests for downloading Chronos-3 and forecasting with it."""

import asyncio
from dataclasses import replace
import hashlib
from pathlib import Path

from aiohttp import ClientError
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
import numpy as np
import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker, AiohttpClientMockResponse
import yarl

from custom_components.hafo.downloads import WAIT_SECONDS, async_ensure_download, download_folder
from custom_components.hafo.errors import ForecastError
from custom_components.hafo.forecasters.chronos import MODEL, Chronos3

from .recorder import ADVANCED, async_add_sensor, async_setup_forecast
from .tiny_network import write_tiny_network

URL = MODEL.url
SETTINGS = {
    "forecast_type": "chronos_3",
    "forecast_days": 2,
    "advanced": {"context_days": 28, **ADVANCED},
    "inputs": [],
}


def _path(hass: HomeAssistant) -> Path:
    return download_folder(hass) / MODEL.name


async def _async_ensure(hass: HomeAssistant) -> None:
    assert Chronos3.download is not None
    await async_ensure_download(hass, Chronos3.download)


@pytest.fixture
def contents(hass: HomeAssistant, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> bytes:
    """Provide the contents of a tiny model, which stands in for the one to download."""
    path = tmp_path / "tiny.safetensors"
    write_tiny_network(path)
    data = path.read_bytes()
    monkeypatch.setattr(Chronos3, "download", replace(MODEL, sha256=hashlib.sha256(data).hexdigest()))
    hass.config.config_dir = str(tmp_path / "config")
    return data


@pytest.fixture
async def load(recorded_hass: HomeAssistant) -> str:
    """Provide a sensor with enough history to forecast."""
    await async_add_sensor(recorded_hass, "sensor.load", [1.0, 2.0] * 100, name="Load")
    return "sensor.load"


async def test_it_is_downloaded_once(hass: HomeAssistant, contents: bytes, aioclient_mock: AiohttpClientMocker) -> None:
    """Forecasts that need it at the same time share a download, and later ones find it there."""
    aioclient_mock.get(URL, content=contents)
    await asyncio.gather(_async_ensure(hass), _async_ensure(hass))
    await _async_ensure(hass)
    assert aioclient_mock.call_count == 1
    assert _path(hass).read_bytes() == contents
    assert [file.name for file in _path(hass).parent.iterdir()] == [_path(hass).name]


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        pytest.param({"exc": ClientError("no route")}, "no route", id="offline"),
        pytest.param({"exc": TimeoutError()}, "TimeoutError", id="timeout"),
        pytest.param({"status": 404}, "status 404", id="missing"),
        pytest.param({"content": b"<html>"}, "damaged", id="not-the-model"),
    ],
)
async def test_a_failed_download(
    hass: HomeAssistant,
    contents: bytes,
    aioclient_mock: AiohttpClientMocker,
    answer: dict[str, object],
    reason: str,
) -> None:
    """It leaves nothing behind, says why, and can be tried again."""
    aioclient_mock.get(URL, **answer)
    with pytest.raises(ForecastError) as error:
        await _async_ensure(hass)
    assert reason in (error.value.translation_placeholders or {})["error"]
    assert list(_path(hass).parent.iterdir()) == []

    aioclient_mock.clear_requests()
    aioclient_mock.get(URL, content=contents)
    await _async_ensure(hass)
    assert _path(hass).exists()


async def test_a_forecast(load: str, hass: HomeAssistant, contents: bytes, aioclient_mock: AiohttpClientMocker) -> None:
    """Setup downloads the model, forecasts with it, and the last forecast that uses it removes it."""
    aioclient_mock.get(URL, content=contents)
    first = await async_setup_forecast(hass, [load], **SETTINGS)
    second = await async_setup_forecast(hass, [load], **SETTINGS)
    state = hass.states.get("sensor.load_forecast")
    assert state is not None
    assert len(state.attributes["forecast"]) == 48
    assert aioclient_mock.call_count == 1

    await hass.config_entries.async_remove(first.entry_id)
    assert _path(hass).exists()
    await hass.config_entries.async_remove(second.entry_id)
    assert not _path(hass).exists()


async def test_swapping_the_forecaster(
    load: str, hass: HomeAssistant, contents: bytes, aioclient_mock: AiohttpClientMocker
) -> None:
    """The form asks how much history to show the model, which stays for changing back until the forecasts are gone."""
    aioclient_mock.get(URL, content=contents)
    entry = await async_setup_forecast(hass, [load], forecast_type="typical_week", forecast_days=2)
    options = hass.config_entries.options

    form = await options.async_init(entry.entry_id)
    await options.async_configure(form["flow_id"], {"forecast_type": "chronos_3"})
    assert entry.runtime_data.settings["forecast_type"] == "typical_week"
    await options.async_configure(form["flow_id"], {})
    await hass.async_block_till_done()
    assert entry.runtime_data.settings["advanced"] == {"context_days": 56, **ADVANCED}
    assert _path(hass).exists()

    form = await options.async_init(entry.entry_id)
    await options.async_configure(form["flow_id"], {"forecast_type": "typical_week"})
    await hass.async_block_till_done()
    assert entry.runtime_data.settings["advanced"] == ADVANCED
    assert _path(hass).exists()

    other = await async_setup_forecast(hass, [load])
    await hass.config_entries.async_remove(other.entry_id)
    assert _path(hass).exists()
    await hass.config_entries.async_remove(entry.entry_id)
    assert not _path(hass).exists()


async def test_setup_waits_for_the_download(
    load: str, hass: HomeAssistant, contents: bytes, aioclient_mock: AiohttpClientMocker
) -> None:
    """Setup is tried again later, and says why."""
    aioclient_mock.get(URL, exc=ClientError("no route"))
    entry = await async_setup_forecast(hass, [load], **SETTINGS)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert "no route" in (entry.reason or "")


@pytest.fixture
def slow(contents: bytes, aioclient_mock: AiohttpClientMocker, freezer: FrozenDateTimeFactory) -> asyncio.Event:
    """Provide what a download waits for, for longer than anyone waits for it."""
    finish = asyncio.Event()

    async def answer(method: str, url: yarl.URL, _data: object) -> AiohttpClientMockResponse:
        freezer.tick(WAIT_SECONDS + 1)
        await finish.wait()
        return AiohttpClientMockResponse(method, url, response=contents)

    aioclient_mock.get(URL, side_effect=answer)
    return finish


async def test_a_download_that_takes_long(
    load: str,
    hass: HomeAssistant,
    slow: asyncio.Event,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Nothing waits for it, and the forecast is set up once it is there."""
    entry = await async_setup_forecast(hass, [load], **SETTINGS)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert "still being downloaded from huggingface.co" in (entry.reason or "")

    slow.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    freezer.tick(10)
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done(wait_background_tasks=True)
    assert entry.state is ConfigEntryState.LOADED
    assert aioclient_mock.call_count == 1


async def test_removing_a_forecast_while_downloading(load: str, hass: HomeAssistant, slow: asyncio.Event) -> None:
    """The download stops, and leaves nothing behind."""
    entry = await async_setup_forecast(hass, [load], **SETTINGS)
    assert [file.suffix for file in download_folder(hass).iterdir()] == [".partial"]
    await hass.config_entries.async_remove(entry.entry_id)
    slow.set()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert list(download_folder(hass).iterdir()) == []


async def test_a_sensor_that_went_silent(recorded_hass: HomeAssistant, contents: bytes) -> None:
    """Without readings in what the network is shown, there is nothing to forecast from."""
    _path(recorded_hass).parent.mkdir(parents=True)
    _path(recorded_hass).write_bytes(contents)
    values = [1.0, 2.0] * 100 + [np.nan] * 24 * 27
    await async_add_sensor(recorded_hass, "sensor.load", values, name="Load")
    entry = await async_setup_forecast(recorded_hass, ["sensor.load"], **SETTINGS)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert "sensor.load has 1 days of hourly statistics in the last 28 days" in (entry.reason or "")
