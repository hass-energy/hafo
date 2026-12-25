"""Tests for the forecast sensors."""

from datetime import timedelta

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import entity_registry as er
import numpy as np
import pytest

from custom_components.hafo.calendar import epoch_hour, hour_time

from .recorder import NOW, async_add_sensor, async_setup_forecast

HOURS = 8 * 24
LOAD = 2.0 + np.arange(HOURS) / 100


def _state(hass: HomeAssistant, entity_id: str) -> State:
    state = hass.states.get(entity_id)
    assert state is not None
    return state


@pytest.fixture(autouse=True)
async def sensors(recorded_hass: HomeAssistant) -> None:
    """Provide sensors of different kinds with history, and one without."""
    await async_add_sensor(recorded_hass, "sensor.load", LOAD, name="Load")
    await async_add_sensor(recorded_hass, "sensor.ac", [500.0] * HOURS, name="AC", unit="W")
    await async_add_sensor(recorded_hass, "sensor.room", LOAD, name="Room", unit="°C", kind="temperature")
    await async_add_sensor(recorded_hass, "sensor.new", name="New")


async def test_each_output_has_a_sensor(hass: HomeAssistant) -> None:
    """A sensor holds this hour's value, and the forecast in the format HAEO reads."""
    await async_setup_forecast(hass, ["sensor.load", "sensor.load - sensor.ac"])
    expected = LOAD[-7 * 24 :] - 0.5
    now = hour_time(epoch_hour(NOW))

    state = _state(hass, "sensor.load_ac_forecast")
    assert state.name == "Load - AC Forecast"
    assert float(state.state) == pytest.approx(expected[0])
    attributes = state.attributes
    assert [point["time"] for point in attributes["forecast"]] == [
        (now + timedelta(hours=hour)).isoformat() for hour in range(7 * 24)
    ]
    assert [point["value"] for point in attributes["forecast"]] == pytest.approx(expected)
    assert (attributes["unit_of_measurement"], attributes["device_class"]) == ("kW", "power")
    assert attributes["interpolation_mode"] == "previous"
    assert (attributes["output"], attributes["history_days"]) == ("sensor.load - sensor.ac", 7)
    assert float(_state(hass, "sensor.load_forecast").state) == pytest.approx(expected[0] + 0.5)


@pytest.mark.parametrize(
    ("output", "unit", "device_class"),
    [
        ("sensor.room * 2", "°C", "temperature"),
        ("sensor.load / sensor.ac", None, None),
        ("sensor.load * 0 + sensor.ac", "kW", "power"),
    ],
)
async def test_the_device_class_fits_the_unit(
    hass: HomeAssistant, output: str, unit: str | None, device_class: str | None
) -> None:
    """A ratio of two powers isn't a power."""
    entry = await async_setup_forecast(hass, [output])
    (sensor,) = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    attributes = _state(hass, sensor.entity_id).attributes
    assert (attributes.get("unit_of_measurement"), attributes.get("device_class")) == (unit, device_class)


async def test_the_likely_range(hass: HomeAssistant) -> None:
    """Each point has its range next to its value."""
    await async_setup_forecast(hass, ["sensor.load"], history_days=1)
    point = _state(hass, "sensor.load_forecast").attributes["forecast"][0]
    # The load rises by as much every day, which repeating a day misses by
    assert point["value"] + 0.24 == pytest.approx(point["p50"], abs=0.02)
    assert point["p10"] <= point["p50"] <= point["p90"]


async def test_no_range_yet(hass: HomeAssistant) -> None:
    """A forecast from too little history to tell has no range."""
    await async_add_sensor(hass, "sensor.recent", LOAD[-24:], name="Recent")
    await async_setup_forecast(hass, ["sensor.recent"], history_days=1)
    assert set(_state(hass, "sensor.recent_forecast").attributes["forecast"][0]) == {"time", "value"}


async def test_a_device_class_of_its_own(hass: HomeAssistant) -> None:
    """A template sensor can have a device class that Home Assistant doesn't know."""
    hass.states.async_set("sensor.load", "1.0", {"unit_of_measurement": "kW", "device_class": "magic"})
    await async_setup_forecast(hass, ["sensor.load"])
    assert "device_class" not in _state(hass, "sensor.load_forecast").attributes


@pytest.mark.parametrize("output", ["sensor.new", "sensor.load / (sensor.load - sensor.load)"])
async def test_an_output_without_history_leaves_the_others_working(hass: HomeAssistant, output: str) -> None:
    """Only its own sensor is unavailable, also when its equation never has a result."""
    entry = await async_setup_forecast(hass, [output, "sensor.load"])
    assert list(entry.runtime_data.data) == ["sensor.load"]
    sensors = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    (missing,) = [sensor.entity_id for sensor in sensors if sensor.entity_id != "sensor.load_forecast"]
    assert _state(hass, missing).state == "unavailable"
    assert float(_state(hass, "sensor.load_forecast").state) > 0
