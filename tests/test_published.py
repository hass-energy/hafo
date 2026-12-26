"""Tests for reading the forecasts that entities publish."""

from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.weather import Forecast
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
import numpy as np
import pytest

from custom_components.hafo.calendar import epoch_hour
from custom_components.hafo.published import async_get_forecasts, hourly_averages
from tools.weather import async_add_weather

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
        pytest.param(_points(4, 2, first=0.5), [3.5, 2.5, np.nan], id="parts-of-hours"),
        pytest.param(
            [*_points(1), *_points(5, 5, 2, first=1, every=0)[:1], *_points(2, 2, first=1, every=2)],
            [3, 2, 2],
            id="step",
        ),
        pytest.param(_points(5, 5, first=-9), [np.nan] * 3, id="in-the-past"),
        pytest.param([{"time": HOUR, "value": 2}, *_points(2, first=3)], [2, 2, 2], id="time-is-not-text"),
        pytest.param([*_points(1, 1), {"time": "later", "value": 9}, {"value": 9}, 9], [1, np.nan, np.nan], id="junk"),
    ],
)
async def test_hourly_averages(hass: HomeAssistant, forecast: object, expected: list[float]) -> None:
    """Points are joined by lines, and hours they don't cover are unknown."""
    hass.states.async_set("sensor.a", "1", {"forecast": forecast})
    found = await async_get_forecasts(hass, ["sensor.a"], START, 3)
    np.testing.assert_allclose(hourly_averages(found["sensor.a"].values), expected)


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
    found = await async_get_forecasts(hass, ["sensor.a"], START, 3)
    np.testing.assert_allclose(hourly_averages(found["sensor.a"].values), expected)


@pytest.mark.parametrize("forecast", [[], "sunny", [{"time": "later", "value": 9}]])
async def test_something_else_is_not_a_forecast(hass: HomeAssistant, forecast: object) -> None:
    """It counts as if there was none."""
    hass.states.async_set("sensor.a", "1", {"forecast": forecast, "interpolation_mode": "previous"})
    assert await async_get_forecasts(hass, ["sensor.a"], START, 3) == {}


async def test_only_entities_with_a_forecast_have_one(hass: HomeAssistant) -> None:
    """Each is in the unit of its entity."""
    hass.states.async_set("sensor.a", "1", {"forecast": _points(3, 3), "unit_of_measurement": "kW"})
    hass.states.async_set("sensor.b", "1", {"unit_of_measurement": "W"})
    found = await async_get_forecasts(hass, ["sensor.a", "sensor.b", "sensor.gone"], START, 1)
    assert {
        entity_id: (hourly_averages(series.values).tolist(), series.unit) for entity_id, series in found.items()
    } == {"sensor.a": ([3], "kW")}


@pytest.mark.parametrize(
    ("value", "expected", "unit"),
    [
        pytest.param("temperature", [20.5, 21.5, np.nan], "°C", id="moments"),
        pytest.param("dew_point", [10, 10, np.nan], "°C", id="unit-of-another-name"),
        pytest.param("precipitation", [0, 2, 4], "mm/h", id="whole-hours"),
        pytest.param("humidity", [50, 50, np.nan], "%", id="share"),
    ],
)
async def test_what_a_weather_entity_forecasts(
    hass: HomeAssistant, value: str, expected: list[float], unit: str
) -> None:
    """It says how the weather is when an hour starts, and how much rain falls in it."""
    await async_add_weather(
        hass,
        [
            Forecast(
                datetime=(HOUR + timedelta(hours=hour)).isoformat(),
                native_temperature=20 + hour,
                native_dew_point=10,
                humidity=50,
                native_precipitation=2 * hour,
            )
            for hour in range(3)
        ],
    )
    found = await async_get_forecasts(hass, [f"weather.home.{value}"], START, 3)
    np.testing.assert_allclose(hourly_averages(found[f"weather.home.{value}"].values), expected)
    assert found[f"weather.home.{value}"].unit == unit


async def test_weather_entities_without_a_forecast(hass: HomeAssistant) -> None:
    """They are left out when they don't have the value, any hours, or an entity at all."""
    assert await async_get_forecasts(hass, ["weather.home.temperature"], START, 3) == {}
    await async_add_weather(hass, None)
    names = [
        "weather.home.temperature",
        "weather.home.wind_speed",
        "weather.gone.temperature",
        "weather.my__home.temperature",
    ]
    assert await async_get_forecasts(hass, names, START, 3) == {}


async def test_a_weather_entity_without_hourly_forecasts(hass: HomeAssistant) -> None:
    """The service refuses it, and it counts as if there was none."""
    await async_add_weather(hass, None)
    hass.states.async_set("weather.daily", "sunny", {"temperature": 20, "temperature_unit": "°C"})
    assert await async_get_forecasts(hass, ["weather.daily.temperature"], START, 3) == {}
