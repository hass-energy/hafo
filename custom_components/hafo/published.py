"""Forecasts that entities publish, as future values of inputs."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from itertools import pairwise
from operator import itemgetter

from homeassistant.components.weather import SERVICE_GET_FORECASTS
from homeassistant.components.weather.const import DOMAIN as WEATHER_DOMAIN
from homeassistant.const import ATTR_ENTITY_ID, ATTR_UNIT_OF_MEASUREMENT, PERCENTAGE, UnitOfPower
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
import numpy as np

from .calendar import SECONDS_PER_HOUR, Floats
from .const import ATTR_FORECAST, ATTR_INTERPOLATION_MODE, INTERPOLATION_MODE_PREVIOUS
from .forecasters.features import mean_of_known
from .history import Series

# How often a forecast is read within each hour
READS_PER_HOUR = 12

# The attribute that a weather entity's unit for a value is in, where it isn't named after it
_WEATHER_UNITS = {"apparent_temperature": "temperature", "dew_point": "temperature", "wind_gust_speed": "wind_speed"}
_WEATHER_SHARES = ("humidity", "cloud_coverage", "precipitation_probability")
# What a weather entity forecasts for an hour as a whole, and not for the moment it starts
_WEATHER_OF_AN_HOUR = ("precipitation", "precipitation_probability")

type Points = list[tuple[float, float]]
"""Times and values in order, to be joined by straight lines. A step has two values at one time."""

_TIME = "time"


@dataclass(frozen=True)
class Format:
    """How an integration publishes a forecast: a list of times and values in one or more attributes."""

    attributes: tuple[str, ...]
    value: str | None
    """The key of an item's value, or None when it is named after the entity."""
    time: str = _TIME
    unit: str | None = None
    """The unit of the values, or None when it is that of the entity."""
    held: bool = True
    """Whether each value holds until the next, instead of being joined to it by a straight line."""
    delay: int = 0
    """How many seconds after its time a value is for."""
    feed_in_negated: bool = False
    """Whether prices for feeding in have the opposite sign of the entity's state."""
    zero_after: int | None = None
    """How many seconds each value is for, when periods of 0 are left out."""


# HAEO reads these formats as well
FORMATS = (
    # HAFO and HAEO
    Format((ATTR_FORECAST,), "value", held=False),
    # AEMO NEM Data
    Format((ATTR_FORECAST,), "price", "start_time"),
    # Amber Electric
    Format(("forecasts",), "per_kwh", "start_time"),
    # Amber2MQTT
    Format(("Forecasts",), "advanced_price_predicted", "start_time", feed_in_negated=True),
    # Flow Power
    Format(("forecast_dict",), "price"),
    # Nord Pool
    Format(("raw_today", "raw_tomorrow"), "value", "start"),
    # Open-Meteo Solar Forecast. It gives the power at a moment, under a time 15 minutes before that.
    Format(("watts",), "watts", unit=UnitOfPower.WATT, held=False, delay=15 * 60),
    # Volcast, which also has values under the name that Solcast uses
    Format(("detailedForecast",), "power_w", "period_start", UnitOfPower.WATT, zero_after=5 * 60),
    # Solcast
    Format(("detailedForecast",), "pv_estimate", "period_start", UnitOfPower.KILO_WATT),
    # EMHASS
    *(
        Format((attribute,), None, "date")
        for attribute in (
            "forecasts",
            "deferrables_schedule",
            "predicted_temperatures",
            "battery_scheduled_power",
            "battery_scheduled_soc",
            "unit_load_cost_forecasts",
            "unit_prod_price_forecasts",
            "scheduled_forecast",
        )
    ),
)


# The attributes that can hold a forecast
FORECAST_ATTRIBUTES = tuple(dict.fromkeys(name for form in FORMATS for name in form.attributes))


async def async_get_forecasts(
    hass: HomeAssistant, entity_ids: Iterable[str], start: int, length: int
) -> dict[str, Series]:
    """Return the forecast of each entity that has one, over ``length`` hours from the epoch hour ``start``.

    Each has ``READS_PER_HOUR`` values an hour, NaN where the forecast doesn't
    cover them, as forecasts can start and end at any minute. A value that a
    weather entity forecasts goes by a name like ``weather.home.temperature``.
    """
    weather: dict[str, Sequence[object]] = {}
    found: dict[str, Series] = {}
    for entity_id in entity_ids:
        domain, name, *value = entity_id.split(".")
        if not value:
            points, unit = _published(hass.states.get(entity_id))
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


def _published(state: State | None) -> tuple[Points, str | None]:
    """Return the points and the unit of an entity's forecast, in the first of the ``FORMATS`` that it is in."""
    if state is None:
        return [], None
    for form in FORMATS:
        value_key = form.value or state.object_id
        items = [item for name in form.attributes for item in _listed(state.attributes.get(name), value_key)]
        if points := _read(items, form.time, value_key):
            sign = -1 if form.feed_in_negated and state.attributes.get("channel_type") == "feedin" else 1
            points = [(time + form.delay, sign * value) for time, value in points]
            if form.zero_after is not None:
                points = _with_zeros(points, form.zero_after)
            held = form.held or state.attributes.get(ATTR_INTERPOLATION_MODE) == INTERPOLATION_MODE_PREVIOUS
            if held:
                points = _held(points, form.zero_after)
            return points, form.unit or state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
    return [], None


def _with_zeros(points: Points, period: int) -> Points:
    """Return points with a 0 after each whose period ends before the next begins."""
    gaps = [(time + period, 0.0) for (time, _), (following, _) in pairwise(points) if following > time + period]
    return sorted(points + gaps, key=itemgetter(0))


def _listed(items: object, value_key: str) -> Sequence[object]:
    """Return the items of an attribute, where some have the values by their times instead of a list."""
    if isinstance(items, dict):
        return [{_TIME: time, value_key: value} for time, value in items.items()]
    return items if isinstance(items, list) else []


async def _async_get_weather(hass: HomeAssistant, entity_id: str) -> Sequence[object]:
    """Return what a weather entity forecasts for each hour, which is nothing when it can't."""
    # The service refuses some IDs that an equation can have, with an error of another kind
    if hass.states.get(entity_id) is None:
        return []
    try:
        response = await hass.services.async_call(
            WEATHER_DOMAIN,
            SERVICE_GET_FORECASTS,
            {ATTR_ENTITY_ID: entity_id, "type": "hourly"},
            blocking=True,
            return_response=True,
        )
    except HomeAssistantError:
        return []
    entity = (response or {}).get(entity_id)
    hours = entity.get("forecast") if isinstance(entity, dict) else None
    return hours if isinstance(hours, list) else []


def _weather_points(hours: Sequence[object], value: str) -> Points:
    points = _read(hours, "datetime", value)
    return _held(points) if value in _WEATHER_OF_AN_HOUR else points


def _weather_unit(state: State | None, value: str) -> str | None:
    if value in _WEATHER_SHARES:
        return PERCENTAGE
    unit = state and state.attributes.get(f"{_WEATHER_UNITS.get(value, value)}_unit")
    # What falls in an hour is the average rate over it, like that of a sensor of how hard it rains
    return f"{unit}/h" if unit and value == "precipitation" else unit


def _read(items: Sequence[object], time_key: str, value_key: str) -> Points:
    """Return the points in a list of dictionaries, without those that have no time or number."""
    points = [
        (time.timestamp(), value)
        for item in items
        if isinstance(item, dict)
        and (time := _as_time(item.get(time_key))) is not None
        and (value := _as_number(item.get(value_key))) is not None
    ]
    # Two values at one time are a step, so they stay in the order they are given
    return sorted(points, key=itemgetter(0))


def _as_number(value: object) -> float | None:
    try:
        return float(value) if isinstance(value, int | float | str) else None
    except ValueError:
        return None


def _held(points: Points, period: float | None = None) -> Points:
    """Return points that hold each value until the next, and the last for a period or as long as the one before it."""
    if not points:
        return []
    times = [time for time, _ in points]
    if period is None:
        period = times[-1] - times[-2] if len(times) > 1 else SECONDS_PER_HOUR
    times.append(times[-1] + period)
    return [
        (time, value) for (begin, end), (_, value) in zip(pairwise(times), points, strict=True) for time in (begin, end)
    ]


def _as_time(value: object) -> datetime | None:
    """Return a time given as text or as a time, in the local time zone when it doesn't say."""
    time = dt_util.parse_datetime(value) if isinstance(value, str) else value
    return dt_util.as_utc(time) if isinstance(time, datetime) else None
