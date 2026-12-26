"""Forecasts that entities publish, as future values of inputs."""

from collections.abc import Callable, Iterable, Mapping
from datetime import datetime
from itertools import pairwise
from operator import itemgetter
from typing import Any

from homeassistant.components.weather import SERVICE_GET_FORECASTS
from homeassistant.components.weather.const import DOMAIN as WEATHER_DOMAIN
from homeassistant.const import ATTR_ENTITY_ID, ATTR_UNIT_OF_MEASUREMENT, PERCENTAGE
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
import numpy as np

from .calendar import SECONDS_PER_HOUR, Floats
from .const import ATTR_FORECAST, ATTR_INTERPOLATION_MODE, INTERPOLATION_MODE_PREVIOUS
from .forecasters.features import mean_of_known
from .history import Series

# The attributes that can hold a forecast
FORECAST_ATTRIBUTES = (ATTR_FORECAST,)

# How often a forecast is read within each hour
READS_PER_HOUR = 12

# The attribute that a weather entity's unit for a value is in, where it isn't named after it
_WEATHER_UNITS = {"apparent_temperature": "temperature", "dew_point": "temperature", "wind_gust_speed": "wind_speed"}
_WEATHER_SHARES = ("humidity", "cloud_coverage", "precipitation_probability")
# What a weather entity forecasts for an hour as a whole, and not for the moment it starts
_WEATHER_OF_AN_HOUR = ("precipitation", "precipitation_probability")

type Points = list[tuple[float, float]]
"""Times and values in order, to be joined by straight lines. A step has two values at one time."""


async def async_get_forecasts(
    hass: HomeAssistant, entity_ids: Iterable[str], start: int, length: int
) -> dict[str, Series]:
    """Return the forecast of each entity that has one, over ``length`` hours from the epoch hour ``start``.

    Each has ``READS_PER_HOUR`` values an hour, NaN where the forecast doesn't
    cover them, as forecasts can start and end at any minute. A value that a
    weather entity forecasts goes by a name like ``weather.home.temperature``.
    """
    weather: dict[str, list[Any]] = {}
    found: dict[str, Series] = {}
    for entity_id in entity_ids:
        domain, name, *value = entity_id.split(".")
        if not value:
            state = hass.states.get(entity_id)
            points, unit = _published(state), state and state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
        else:
            source = f"{domain}.{name}"
            if source not in weather:
                weather[source] = await _async_get_weather(hass, source)
            points, unit = _weather_points(weather[source], value[0]), _weather_unit(hass.states.get(source), value[0])
        if points:
            found[entity_id] = Series(_read_at_intervals(points, start, length), unit)
    return found


def hourly_averages(values: Floats) -> Floats:
    """Return the average over the part of each hour that a forecast covers, NaN where that is none."""
    return mean_of_known(values.reshape(-1, READS_PER_HOUR).T)


def _read_at_intervals(points: Points, start: int, length: int) -> Floats:
    """Return the value in the middle of each interval that an hour is read in."""
    times, values = np.array(points, dtype=np.float64).T
    reads = (start + (np.arange(length * READS_PER_HOUR) + 0.5) / READS_PER_HOUR) * SECONDS_PER_HOUR
    return np.interp(reads, times, values, left=np.nan, right=np.nan)


def _published(state: State | None) -> Points:
    """Return the points of an entity's list of times and values, which hold until the next one if it says so."""
    if state is None:
        return []
    points = _read(state.attributes.get(ATTR_FORECAST), "time", lambda point: point.get("value"))
    if state.attributes.get(ATTR_INTERPOLATION_MODE) == INTERPOLATION_MODE_PREVIOUS:
        return _held(points)
    return points


async def _async_get_weather(hass: HomeAssistant, entity_id: str) -> list[Any]:
    """Return what a weather entity forecasts for each hour, which is nothing when it can't."""
    # The service refuses some IDs that an equation can have, with an error of another kind
    if hass.states.get(entity_id) is None:
        return []
    try:
        response: Any = await hass.services.async_call(
            WEATHER_DOMAIN,
            SERVICE_GET_FORECASTS,
            {ATTR_ENTITY_ID: entity_id, "type": "hourly"},
            blocking=True,
            return_response=True,
        )
    except HomeAssistantError:
        return []
    return response.get(entity_id, {}).get("forecast", [])


def _weather_points(hours: list[Any], value: str) -> Points:
    points = _read(hours, "datetime", lambda hour: hour.get(value))
    return _held(points) if value in _WEATHER_OF_AN_HOUR else points


def _weather_unit(state: State | None, value: str) -> str | None:
    if value in _WEATHER_SHARES:
        return PERCENTAGE
    unit = state and state.attributes.get(f"{_WEATHER_UNITS.get(value, value)}_unit")
    # What falls in an hour is the average rate over it, like that of a sensor of how hard it rains
    return f"{unit}/h" if unit and value == "precipitation" else unit


def _read(items: object, time_key: str, value_of: Callable[[Mapping[str, Any]], object]) -> Points:
    """Return the points in a list of dictionaries, without those that have no time or number."""
    points = [
        (time.timestamp(), float(value))
        for item in (items if isinstance(items, list) else [])
        if isinstance(item, dict)
        and (time := _as_time(item.get(time_key))) is not None
        and isinstance(value := value_of(item), int | float)
    ]
    # Two values at one time are a step, so they stay in the order they are given
    return sorted(points, key=itemgetter(0))


def _held(points: Points) -> Points:
    """Return points that hold each value until the next, and the last for as long as the one before it."""
    if not points:
        return []
    times = [time for time, _ in points]
    times.append(times[-1] + (times[-1] - times[-2] if len(times) > 1 else SECONDS_PER_HOUR))
    return [
        (time, value) for (begin, end), (_, value) in zip(pairwise(times), points, strict=True) for time in (begin, end)
    ]


def _as_time(value: object) -> datetime | None:
    """Return a time given as text or as a time, in the local time zone when it doesn't say."""
    time = dt_util.parse_datetime(value) if isinstance(value, str) else value
    return dt_util.as_utc(time) if isinstance(time, datetime) else None
