"""Forecasts that entities publish, as future values of inputs."""

from datetime import datetime

from homeassistant.const import ATTR_UNIT_OF_MEASUREMENT
from homeassistant.core import HomeAssistant, State
from homeassistant.util import dt as dt_util
import numpy as np

from .calendar import SECONDS_PER_HOUR, Floats
from .const import ATTR_FORECAST, ATTR_INTERPOLATION_MODE, INTERPOLATION_MODE_PREVIOUS
from .equation import entities_in
from .errors import ForecastError
from .history import Series, evaluate

# How often a forecast is read within each hour
READS_PER_HOUR = 12


def published_forecast(hass: HomeAssistant, equation: str, start: int, length: int) -> Floats:
    """Return an equation's average in each of ``length`` hours from the epoch hour ``start``.

    It is worked out from the forecast attributes of the equation's entities,
    and is NaN where one of them has no forecast.
    """
    states = {entity_id: hass.states.get(entity_id) for entity_id in entities_in(equation)}
    forecasts = {entity_id: _read(state, start, length) for entity_id, state in states.items() if state is not None}
    try:
        return evaluate(equation, forecasts).values
    except ForecastError:
        return np.full(length, np.nan)


def _read(state: State, start: int, length: int) -> Series:
    """Return the hourly averages of an entity's list of times and values.

    Values are joined by straight lines, or hold until the next one when the
    entity says so. The last one then holds for as long as the one before it.
    """
    attribute = state.attributes.get(ATTR_FORECAST)
    points = sorted(
        (time.timestamp(), float(value))
        for point in (attribute if isinstance(attribute, list) else [])
        if isinstance(point, dict)
        and (time := _as_time(point.get("time"))) is not None
        and isinstance(value := point.get("value"), int | float)
    )
    if not points:
        return Series(np.full(length, np.nan))
    times, values = np.array(points).T
    reads = (start + (np.arange(length * READS_PER_HOUR) + 0.5) / READS_PER_HOUR) * SECONDS_PER_HOUR
    if state.attributes.get(ATTR_INTERPOLATION_MODE) == INTERPOLATION_MODE_PREVIOUS:
        end = times[-1] + (times[-1] - times[-2] if len(times) > 1 else SECONDS_PER_HOUR)
        known = (reads >= times[0]) & (reads < end)
        read = np.where(known, values[np.searchsorted(times, reads, side="right") - 1], np.nan)
    else:
        read = np.interp(reads, times, values, left=np.nan, right=np.nan)
    return Series(read.reshape(length, READS_PER_HOUR).mean(axis=1), state.attributes.get(ATTR_UNIT_OF_MEASUREMENT))


def _as_time(value: object) -> datetime | None:
    """Return a time given as text or as a time, in the local time zone when it doesn't say."""
    time = dt_util.parse_datetime(value) if isinstance(value, str) else value
    return dt_util.as_utc(time) if isinstance(time, datetime) else None
