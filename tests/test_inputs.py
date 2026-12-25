"""Tests for bringing inputs together over the past and the hours to forecast."""

from typing import Any

from homeassistant.core import HomeAssistant
import numpy as np
import pytest

from custom_components.hafo.calendar import Calendar, Floats, epoch_hour, hour_time
from custom_components.hafo.history import Series
from custom_components.hafo.inputs import async_get_rows

from .recorder import NOW

START = epoch_hour(NOW)
PAST = 24 * 4
HISTORY = {
    # The same at every hour, so that is the usual pattern as well
    "sensor.flat": Series(np.full(PAST, 5.0), "kW"),
    "sensor.rising": Series(np.arange(PAST, dtype=np.float64), "kW"),
    "sensor.energy": Series(np.full(PAST, 3.0), "kWh"),
}


@pytest.fixture(autouse=True)
def published(hass: HomeAssistant) -> None:
    """Give one of the sensors a forecast, and two others with one for a part of the time."""

    def publish(name: str, first: int, value: float, unit: str) -> None:
        points = [{"time": hour_time(START + first + hour), "value": value} for hour in range(2)]
        attributes: dict[str, Any] = {"forecast": points, "unit_of_measurement": unit}
        hass.states.async_set(name, "1", {**attributes, "interpolation_mode": "previous"})

    publish("sensor.rising", 0, 1000, "W")
    publish("sensor.today", 0, 7, "kW")
    publish("sensor.tomorrow", 1, 8000, "W")
    publish("sensor.outdoor", 0, 20, "°C")
    publish("sensor.energy", 0, 9, "kW")


async def _row(hass: HomeAssistant, equation: str, *forecasts: str) -> tuple[Floats | None, dict[str, str | None]]:
    calendar = Calendar.build(START - PAST, PAST + 4)
    inputs: Any = [{"equation": equation, "forecasts": list(forecasts)}]
    rows, errors = await async_get_rows(hass, inputs, HISTORY, calendar, START)
    return (rows[0] if rows else None), {name: error.translation_key for name, error in errors.items()}


@pytest.mark.parametrize(
    ("equation", "forecasts", "expected"),
    [
        pytest.param("sensor.flat", [], [5, 5, 5, 5], id="usual-pattern"),
        pytest.param("sensor.rising + 0", [], [1, 1], id="its-own"),
        pytest.param("sensor.flat - sensor.rising", [], [4, 4], id="one-of-its-entities-has-none"),
        pytest.param("sensor.energy", [], [3, 3, 3, 3], id="its-own-is-of-something-else"),
        pytest.param("sensor.flat", ["sensor.today"], [7, 7, 5, 5], id="another"),
        pytest.param("sensor.flat", ["sensor.today", "sensor.tomorrow"], [7, 7, 8, 5], id="fills-in"),
        pytest.param("sensor.rising", ["sensor.tomorrow - 1000"], [None, 7, 7], id="instead-of-its-own"),
    ],
)
async def test_the_hours_to_forecast(
    hass: HomeAssistant, equation: str, forecasts: list[str], expected: list[float | None]
) -> None:
    """They come from the first forecast that covers them, and follow the usual pattern after that."""
    row, errors = await _row(hass, equation, *forecasts)
    assert errors == {}
    assert row is not None
    assert len(row) == PAST + 4
    for found, wanted in zip(row[PAST:], expected, strict=False):
        assert wanted is None or found == pytest.approx(wanted)


async def test_the_past_of_an_input_with_a_forecast_is_what_it_was(hass: HomeAssistant) -> None:
    """Without one, it is what the pattern would have said."""
    row, _ = await _row(hass, "sensor.rising")
    assert row is not None
    assert row[PAST - 3 : PAST].tolist() == [PAST - 3, PAST - 2, PAST - 1]
    hass.states.async_remove("sensor.rising")
    row, _ = await _row(hass, "sensor.rising")
    assert row is not None
    assert row[PAST - 1] == PAST - 1 - 48 - 12


@pytest.mark.parametrize(
    ("forecast", "reason"),
    [
        ("sensor.flat", "no_forecast"),
        ("sensor.today -", "equation_unfinished"),
        ("sensor.outdoor", "incompatible_units"),
    ],
)
async def test_an_input_does_without_a_forecast_that_cannot_be_used(
    hass: HomeAssistant, forecast: str, reason: str
) -> None:
    """The weather can be late to load, and the others still count."""
    row, errors = await _row(hass, "sensor.flat", forecast, "sensor.tomorrow")
    assert errors == {forecast: reason}
    assert row is not None
    assert row[PAST:].tolist() == pytest.approx([5, 8, 8, 5])


async def test_an_input_without_history_is_left_out(hass: HomeAssistant) -> None:
    """There is nothing to learn from it."""
    assert await _row(hass, "sensor.today", "sensor.today") == (None, {"sensor.today": "no_history"})
