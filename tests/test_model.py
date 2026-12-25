"""Tests for downloading Chronos-3 and forecasting with it."""

import asyncio
import hashlib
from pathlib import Path

from aiohttp import ClientError
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.hafo import model
from custom_components.hafo.errors import ForecastError
from custom_components.hafo.model import MODEL_URL, async_ensure_model, model_path

from .recorder import async_add_sensor, async_setup_forecast
from .tiny_network import write_tiny_network

SETTINGS = {"forecast_type": "chronos_3", "forecast_days": 2, "inputs": []}


@pytest.fixture
def contents(hass: HomeAssistant, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> bytes:
    """Provide the contents of a tiny model, which stands in for the one to download."""
    path = tmp_path / "tiny.safetensors"
    write_tiny_network(path)
    data = path.read_bytes()
    monkeypatch.setattr(model, "MODEL_SHA256", hashlib.sha256(data).hexdigest())
    hass.config.config_dir = str(tmp_path / "config")
    return data


@pytest.fixture
async def load(recorded_hass: HomeAssistant) -> str:
    """Provide a sensor with enough history to forecast."""
    await async_add_sensor(recorded_hass, "sensor.load", [1.0, 2.0] * 100, name="Load")
    return "sensor.load"


async def test_it_is_downloaded_once(hass: HomeAssistant, contents: bytes, aioclient_mock: AiohttpClientMocker) -> None:
    """Forecasts that need it at the same time share a download, and later ones find it there."""
    aioclient_mock.get(MODEL_URL, content=contents)
    await asyncio.gather(async_ensure_model(hass), async_ensure_model(hass))
    await async_ensure_model(hass)
    assert aioclient_mock.call_count == 1
    assert model_path(hass).read_bytes() == contents
    assert [file.name for file in model_path(hass).parent.iterdir()] == [model_path(hass).name]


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
    aioclient_mock.get(MODEL_URL, **answer)
    with pytest.raises(ForecastError) as error:
        await async_ensure_model(hass)
    assert reason in (error.value.translation_placeholders or {})["error"]
    assert list(model_path(hass).parent.iterdir()) == []

    aioclient_mock.clear_requests()
    aioclient_mock.get(MODEL_URL, content=contents)
    await async_ensure_model(hass)
    assert model_path(hass).exists()


async def test_a_forecast(load: str, hass: HomeAssistant, contents: bytes, aioclient_mock: AiohttpClientMocker) -> None:
    """Setup downloads the model, forecasts with it, and the last forecast that uses it removes it."""
    aioclient_mock.get(MODEL_URL, content=contents)
    first = await async_setup_forecast(hass, [load], **SETTINGS)
    second = await async_setup_forecast(hass, [load], **SETTINGS)
    state = hass.states.get("sensor.load_forecast")
    assert state is not None
    assert len(state.attributes["forecast"]) == 48
    assert aioclient_mock.call_count == 1

    await hass.config_entries.async_remove(first.entry_id)
    assert model_path(hass).exists()
    await hass.config_entries.async_remove(second.entry_id)
    assert not model_path(hass).exists()


async def test_setup_waits_for_the_download(
    load: str, hass: HomeAssistant, contents: bytes, aioclient_mock: AiohttpClientMocker
) -> None:
    """Setup is tried again later, and says why."""
    aioclient_mock.get(MODEL_URL, exc=ClientError("no route"))
    entry = await async_setup_forecast(hass, [load], **SETTINGS)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert "no route" in (entry.reason or "")
