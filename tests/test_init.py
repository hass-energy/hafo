"""Tests for setting up and updating a forecast."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import entity_registry as er
import numpy as np
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.hafo.const import DOMAIN

from .recorder import ADVANCED, NOW, async_add_sensor, async_setup_forecast

WEEK = np.arange(7 * 24, dtype=np.float64)


async def test_a_version_1_entry_keeps_its_sensor(recorded_hass: HomeAssistant) -> None:
    """The one source becomes the only output, and options move in with the rest."""
    await async_add_sensor(recorded_hass, "sensor.load", WEEK, name="Load")
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="hafo_sensor.load",
        data={
            "forecast_type": "historical_shift",
            "source_entity": "sensor.load",
            "history_days": 7.0,
            "source_unit_of_measurement": "kW",
        },
        options={"history_days": 2.0},
    )
    entry.add_to_hass(recorded_hass)
    registry = er.async_get(recorded_hass)
    known = registry.async_get_or_create(
        "sensor", DOMAIN, f"{entry.entry_id}_forecast", suggested_object_id="renamed", config_entry=entry
    )

    await recorded_hass.config_entries.async_setup(entry.entry_id)
    await recorded_hass.async_block_till_done()

    assert (entry.version, entry.unique_id, dict(entry.options)) == (2, None, {})
    assert entry.data == {
        "forecast_type": "historical_shift",
        "outputs": ["sensor.load"],
        "history_days": 2,
        "advanced": ADVANCED,
    }
    assert [found.entity_id for found in registry.entities.values()] == [known.entity_id]
    state = recorded_hass.states.get("sensor.renamed")
    assert state is not None
    assert [point["value"] for point in state.attributes["forecast"]] == WEEK[-48:].tolist()


async def test_setup_is_tried_again_without_history(recorded_hass: HomeAssistant) -> None:
    """Statistics can still build up."""
    await async_add_sensor(recorded_hass, "sensor.load", name="Load")
    entry = await async_setup_forecast(recorded_hass, ["sensor.load"])
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert entry.reason is not None
    assert "sensor.load" in entry.reason


@pytest.mark.parametrize("time_zone", ["Europe/Amsterdam", "Asia/Kolkata"])
async def test_a_new_forecast_is_made_every_hour(
    recorded_hass: HomeAssistant, freezer: FrozenDateTimeFactory, time_zone: str
) -> None:
    """The forecast moves on once the last hour's statistics are in, also where local hours start at half past."""
    await recorded_hass.config.async_set_time_zone(time_zone)
    await async_add_sensor(recorded_hass, "sensor.load", WEEK, name="Load")
    entry = await async_setup_forecast(recorded_hass, ["sensor.load"])
    first = entry.runtime_data.data["sensor.load"].forecast

    for time in (NOW.replace(minute=59), NOW.replace(minute=1) + timedelta(hours=1)):
        freezer.move_to(time)
        async_fire_time_changed(recorded_hass)
        await recorded_hass.async_block_till_done(wait_background_tasks=True)

    assert entry.runtime_data.data["sensor.load"].forecast == first[1:]


async def test_sensors_that_load_later(recorded_hass: HomeAssistant) -> None:
    """What a forecast takes from its entities is right as soon as Home Assistant has started."""
    await async_add_sensor(recorded_hass, "sensor.load", WEEK, name="Load")
    recorded_hass.states.async_remove("sensor.load")
    recorded_hass.set_state(CoreState.starting)
    await async_setup_forecast(recorded_hass, ["sensor.load"])
    (entity_id,) = recorded_hass.states.async_entity_ids("sensor")

    await async_add_sensor(recorded_hass, "sensor.load", name="Load")
    recorded_hass.set_state(CoreState.running)
    recorded_hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await recorded_hass.async_block_till_done(wait_background_tasks=True)

    state = recorded_hass.states.get(entity_id)
    assert state is not None
    assert (state.name, state.attributes["device_class"]) == ("Load Forecast", "power")


async def test_an_entry_of_a_later_minor_version(recorded_hass: HomeAssistant) -> None:
    """Going back to an earlier version of hafo leaves an entry it can still read as it is."""
    await async_add_sensor(recorded_hass, "sensor.load", WEEK, name="Load")
    data = {"forecast_type": "historical_shift", "outputs": ["sensor.load"], "history_days": 7, "advanced": ADVANCED}
    entry = MockConfigEntry(domain=DOMAIN, version=2, minor_version=2, data=data)
    entry.add_to_hass(recorded_hass)
    assert await recorded_hass.config_entries.async_setup(entry.entry_id)
    assert entry.data == data


async def test_unknown_forecast_type(recorded_hass: HomeAssistant) -> None:
    """An entry from a newer version isn't forecast in some other way."""
    entry = await async_setup_forecast(recorded_hass, ["sensor.load"], forecast_type="magic")
    assert entry.state is ConfigEntryState.SETUP_ERROR


@pytest.mark.usefixtures("recorded_hass")
async def test_unload(hass: HomeAssistant) -> None:
    """The sensors go away."""
    await async_add_sensor(hass, "sensor.load", WEEK, name="Load")
    entry = await async_setup_forecast(hass, ["sensor.load"])
    assert await hass.config_entries.async_unload(entry.entry_id)
    state = hass.states.get("sensor.load_forecast")
    assert state is not None
    assert state.state == "unavailable"


async def test_an_input_drives_the_forecast(recorded_hass: HomeAssistant) -> None:
    """The forecast an input publishes is used, and an input without history is left out."""
    warm = np.random.default_rng(0).uniform(10, 30, 21).repeat(24)
    await async_add_sensor(recorded_hass, "sensor.load", warm / 10, name="Load")
    await async_add_sensor(recorded_hass, "sensor.outdoor", warm, name="Outdoor", unit="°C", kind="temperature")
    points = [
        {"time": (NOW + timedelta(hours=hour)).isoformat(), "value": value} for hour, value in ((-1, 25), (60, 25))
    ]
    recorded_hass.states.async_set("sensor.outdoor", "25", {"unit_of_measurement": "°C", "forecast": points})

    entry = await async_setup_forecast(
        recorded_hass,
        ["sensor.load"],
        forecast_type="regression",
        inputs=[{"equation": "sensor.outdoor", "forecasts": []}, {"equation": "sensor.gone", "forecasts": []}],
        forecast_days=2,
    )

    values = [point.value for point in entry.runtime_data.data["sensor.load"].forecast]
    assert len(values) == 48
    assert values[-12:] == pytest.approx([2.5] * 12, abs=0.2)


async def test_an_input_that_loads_later(recorded_hass: HomeAssistant) -> None:
    """Its forecast counts as soon as Home Assistant has started."""
    warm = np.random.default_rng(0).uniform(10, 30, 21).repeat(24)
    await async_add_sensor(recorded_hass, "sensor.load", warm / 10, name="Load")
    await async_add_sensor(recorded_hass, "sensor.outdoor", warm, name="Outdoor", unit="°C", kind="temperature")
    recorded_hass.set_state(CoreState.starting)
    entry = await async_setup_forecast(
        recorded_hass,
        ["sensor.load"],
        forecast_type="regression",
        inputs=[{"equation": "sensor.outdoor", "forecasts": []}],
        forecast_days=2,
    )

    points = [{"time": (NOW + timedelta(hours=hour)).isoformat(), "value": 25} for hour in (-1, 60)]
    recorded_hass.states.async_set("sensor.outdoor", "25", {"unit_of_measurement": "°C", "forecast": points})
    recorded_hass.set_state(CoreState.running)
    recorded_hass.bus.async_fire(EVENT_HOMEASSISTANT_STARTED)
    await recorded_hass.async_block_till_done(wait_background_tasks=True)

    values = [point.value for point in entry.runtime_data.data["sensor.load"].forecast]
    assert values[-12:] == pytest.approx([2.5] * 12, abs=0.2)
