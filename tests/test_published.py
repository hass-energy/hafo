"""Tests for reading the forecasts that entities publish."""

from datetime import datetime, timedelta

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


def _points(*values: float, every: float = 1, first: float = 0) -> list[dict[str, object]]:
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
            [*_points(1, 1), {"time": HOUR + timedelta(hours=2), "value": "?"}], [1, np.nan, np.nan], id="text"
        ),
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


def _items(time: str, name: str, *values: object, every: float = 1, first: float = 0) -> list[dict[str, object]]:
    """Return a forecast with other names for the time and the value."""
    times = [HOUR + timedelta(hours=first + number * every) for number in range(len(values))]
    return [{time: begin.isoformat(), name: value} for begin, value in zip(times, values, strict=True)]


def _by_time(*values: float, every: float, first: float = 0) -> dict[str, float]:
    return {(HOUR + timedelta(hours=first + number * every)).isoformat(): value for number, value in enumerate(values)}


@pytest.mark.parametrize(
    ("attributes", "expected", "unit"),
    [
        pytest.param({"forecast": _items("start_time", "price", 1, 2, 3, 5, every=0.5)}, [1.5, 4], "own", id="aemo"),
        pytest.param(
            {"forecasts": _items("start_time", "per_kwh", 1, 2, 3, 5, every=0.5)}, [1.5, 4], "own", id="amber"
        ),
        pytest.param(
            {"Forecasts": _items("start_time", "advanced_price_predicted", 1, 2)}, [1, 2], "own", id="amber2mqtt"
        ),
        pytest.param(
            {"Forecasts": _items("start_time", "advanced_price_predicted", 1, 2), "channel_type": "feedin"},
            [-1, -2],
            "own",
            id="amber2mqtt-feed-in",
        ),
        pytest.param(
            {"forecasts": _items("start_time", "per_kwh", 1, 2), "channel_type": "feedin"},
            [1, 2],
            "own",
            id="amber-feed-in",
        ),
        pytest.param({"forecast_dict": _by_time(1, 2, 3, 5, every=0.5)}, [1.5, 4], "own", id="flow-power"),
        pytest.param(
            {"raw_today": _items("start", "value", 1), "raw_tomorrow": _items("start", "value", 2, first=1)},
            [1, 2],
            "own",
            id="nord-pool",
        ),
        pytest.param({"raw_today": _items("start", "value", 1, 2), "raw_tomorrow": []}, [1, 2], "own", id="only-today"),
        pytest.param({"watts": _by_time(0, 100, 200, every=1, first=-0.25)}, [50, 150], "W", id="open-meteo"),
        pytest.param(
            {
                "detailedForecast": [
                    {**item, "pv_estimate": 9}
                    for item in _items("period_start", "power_w", *[6] * 6, *[12] * 6, 24, every=1 / 12)
                ]
            },
            [9, 24],
            "W",
            id="volcast",
        ),
        pytest.param(
            {"detailedForecast": _items("period_start", "pv_estimate", 1, 3, 2, 2, every=0.5)},
            [2, 2],
            "kW",
            id="solcast",
        ),
        pytest.param({"forecasts": _items("date", "a", "1.5", "2.5")}, [1.5, 2.5], "own", id="emhass"),
        pytest.param({"battery_scheduled_power": _items("date", "a", "1", "-2")}, [1, -2], "own", id="emhass-battery"),
    ],
)
async def test_formats_of_other_integrations(
    hass: HomeAssistant, attributes: dict[str, object], expected: list[float], unit: str
) -> None:
    """Prices and averages hold for their period, and power at a moment is joined by lines."""
    hass.states.async_set("sensor.a", "1", {**attributes, "unit_of_measurement": "own"})
    found = (await async_get_forecasts(hass, ["sensor.a"], START, 2))["sensor.a"]
    np.testing.assert_allclose(hourly_averages(found.values), expected)
    assert found.unit == unit


async def test_periods_without_power_are_left_out(hass: HomeAssistant) -> None:
    """Volcast does so at night, when the last value doesn't go on."""
    hours = [*_items("period_start", "power_w", 12), *_items("period_start", "power_w", 24, first=2)]
    hass.states.async_set("sensor.a", "1", {"detailedForecast": hours})
    found = await async_get_forecasts(hass, ["sensor.a"], START, 4)
    np.testing.assert_allclose(hourly_averages(found["sensor.a"].values), [1, 0, 24, np.nan])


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
        "weather.home.precipitation",
        "weather.gone.temperature",
        "weather.my__home.temperature",
    ]
    assert await async_get_forecasts(hass, names, START, 3) == {}


async def test_a_weather_entity_without_hourly_forecasts(hass: HomeAssistant) -> None:
    """The service refuses it, and it counts as if there was none."""
    await async_add_weather(hass, None)
    hass.states.async_set("weather.daily", "sunny", {"temperature": 20, "temperature_unit": "°C"})
    assert await async_get_forecasts(hass, ["weather.daily.temperature"], START, 3) == {}
