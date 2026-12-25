"""Tests for reading the forecasts that entities publish."""

from datetime import datetime, timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
import numpy as np
import pytest

from custom_components.hafo.calendar import epoch_hour
from custom_components.hafo.published import published_forecast

from .recorder import NOW

START = epoch_hour(NOW)
HOUR = datetime(2026, 6, 15, 12, tzinfo=dt_util.UTC)


def _points(*values: float, every: float = 1, first: float = 0) -> list[dict[str, Any]]:
    return [
        {"time": (HOUR + timedelta(hours=first + number * every)).isoformat(), "value": value}
        for number, value in enumerate(values)
    ]


@pytest.mark.parametrize(
    ("forecast", "expected"),
    [
        pytest.param(_points(0, 1, 2, 3), [0.5, 1.5, 2.5], id="hourly"),
        pytest.param(_points(0, 2, 4, every=1.5), [2 / 3, 2, 10 / 3], id="other-interval"),
        pytest.param(_points(1, 1), [1, np.nan, np.nan], id="too-short"),
        pytest.param(_points(5, 5, first=-9), [np.nan] * 3, id="in-the-past"),
        pytest.param([{"time": HOUR, "value": 2}, *_points(2, first=3)], [2, 2, 2], id="time-is-not-text"),
        pytest.param([*_points(1, 1), {"time": "later", "value": 9}, {"value": 9}, 9], [1, np.nan, np.nan], id="junk"),
        pytest.param([], [np.nan] * 3, id="empty"),
        pytest.param("sunny", [np.nan] * 3, id="something-else"),
    ],
)
async def test_hourly_averages(hass: HomeAssistant, forecast: object, expected: list[float]) -> None:
    """Points are joined by lines, and hours they don't cover are unknown."""
    hass.states.async_set("sensor.a", "1", {"forecast": forecast})
    np.testing.assert_allclose(published_forecast(hass, "sensor.a", START, 3), expected)


@pytest.mark.parametrize(
    ("forecast", "expected"),
    [
        pytest.param(_points(0, 6, 1), [0, 6, 1], id="hourly"),
        pytest.param(_points(0, 6, 1, 3, every=0.5), [3, 2, np.nan], id="half-hourly"),
        pytest.param(_points(4, first=1), [np.nan, 4, np.nan], id="one"),
    ],
)
async def test_values_that_hold(hass: HomeAssistant, forecast: object, expected: list[float]) -> None:
    """The forecasts of hafo itself are averages of the hour each starts, so none is moved into the hour before."""
    hass.states.async_set("sensor.a", "1", {"forecast": forecast, "interpolation_mode": "previous"})
    np.testing.assert_allclose(published_forecast(hass, "sensor.a", START, 3), expected)


async def test_equations_use_the_forecast_of_each_entity(hass: HomeAssistant) -> None:
    """All of them need one, and units are converted."""
    hass.states.async_set("sensor.a", "1", {"forecast": _points(3, 3), "unit_of_measurement": "kW"})
    hass.states.async_set("sensor.b", "1", {"forecast": _points(500, 500), "unit_of_measurement": "W"})
    hass.states.async_set("sensor.c", "1", {"unit_of_measurement": "W"})
    assert published_forecast(hass, "sensor.a - sensor.b", START, 1) == pytest.approx([2.5])
    assert np.isnan(published_forecast(hass, "sensor.a - sensor.c", START, 1)).all()
    assert np.isnan(published_forecast(hass, "sensor.a - sensor.gone", START, 1)).all()
