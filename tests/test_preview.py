"""Tests for what the form shows of an input."""

from datetime import timedelta

from homeassistant.core import HomeAssistant
import numpy as np
import pytest
from pytest_homeassistant_custom_component.typing import WebSocketGenerator

from custom_components.hafo.calendar import epoch_hour, hour_time
from custom_components.hafo.frontend import async_register_frontend

from .recorder import NOW, async_add_sensor

START = epoch_hour(NOW)


async def test_what_is_known_of_an_input(recorded_hass: HomeAssistant, hass_ws_client: WebSocketGenerator) -> None:
    """The last two days and the next week, with the equation that tells each hour and gaps where nothing does."""
    hass = recorded_hass
    values = np.full(24 * 20, 5.0)
    values[-1] = np.nan
    await async_add_sensor(hass, "sensor.load", values, name="Load")
    points = [{"time": hour_time(START) + timedelta(hours=hour), "value": 7000} for hour in range(3)]
    hass.states.async_set("sensor.later", "1", {"forecast": points, "unit_of_measurement": "W"})
    await async_register_frontend(hass)
    client = await hass_ws_client(hass)

    await client.send_json_auto_id({"type": "hafo/preview_input", "input": ["sensor.load", "sensor.later"]})
    shown = (await client.receive_json())["result"]
    assert shown == {
        "start": (START - 48) * 3600,
        "past": [5] * 47 + [None],
        "ahead": [7] * 2 + [5] * 166,
        "sources": ["sensor.later"] * 2 + [None] * 166,
        "unit": "kW",
    }


@pytest.mark.parametrize("equations", [["sensor.gone"], ["sensor.gone -"]])
async def test_nothing_is_shown_without_history(
    recorded_hass: HomeAssistant, hass_ws_client: WebSocketGenerator, equations: list[str]
) -> None:
    """The form then says what is missing."""
    await async_register_frontend(recorded_hass)
    client = await hass_ws_client(recorded_hass)
    await client.send_json_auto_id({"type": "hafo/preview_input", "input": equations})
    answer = await client.receive_json()
    assert (answer["success"], answer["result"]) == (True, None)
