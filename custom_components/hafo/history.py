"""Hourly history of entities from the recorder, and equations of such series."""

from collections.abc import Mapping
from dataclasses import dataclass

from homeassistant.components.recorder.statistics import (
    STATISTIC_UNIT_TO_UNIT_CONVERTER,
    get_display_unit,
    get_metadata,
    statistics_during_period,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.recorder import get_instance
import numpy as np

from .calendar import SECONDS_PER_HOUR, Floats, hour_time
from .equation import Entity, EquationSyntaxError, Operator, parse
from .errors import ForecastError, Reason
from .stuck import without_stuck_readings


@dataclass(frozen=True)
class Series:
    """The average over each hour, NaN where unknown, and the unit it is in."""

    values: Floats
    unit: str | None = None


async def async_get_history(hass: HomeAssistant, entity_ids: set[str], start: int, length: int) -> dict[str, Series]:
    """Return the history of each entity that has any, over ``length`` hours from the epoch hour ``start``."""
    return await get_instance(hass).async_add_executor_job(_read_statistics, hass, entity_ids, start, length)


def _read_statistics(hass: HomeAssistant, entity_ids: set[str], start: int, length: int) -> dict[str, Series]:
    """Return the history of each entity, without readings it was stuck on."""
    begin, end = hour_time(start), hour_time(start + length)
    rows = statistics_during_period(hass, begin, end, entity_ids, "hour", None, {"mean"})
    metadata = get_metadata(hass, statistic_ids=entity_ids)
    history: dict[str, Series] = {}
    for entity_id, hours in rows.items():
        values = np.full(length, np.nan)
        for row in hours:
            if (mean := row.get("mean")) is not None:
                values[int(row.get("start", 0)) // SECONDS_PER_HOUR - start] = mean
        about = metadata[entity_id][1]
        unit = get_display_unit(hass, entity_id, about["unit_class"], about["unit_of_measurement"])
        if np.isfinite(readings := without_stuck_readings(values)).any():
            history[entity_id] = Series(readings, unit)
    return history


def evaluate(equation: str, known: Mapping[str, Series], missing: Reason = Reason.NO_HISTORY) -> Series:
    """Return an equation's result, unknown in the hours any of its entities is.

    An entity that isn't among the ``known`` ones is an error, for the reason ``missing``.
    """
    try:
        steps = parse(equation)
    except EquationSyntaxError as error:
        raise ForecastError(error.fault, text=error.text) from error
    stack: list[Series] = []
    for step in steps:
        match step:
            case Entity(entity_id):
                if entity_id not in known:
                    raise ForecastError(missing, entity=entity_id)
                stack.append(known[entity_id])
            case Operator.NEGATE:
                last = stack.pop()
                stack.append(Series(-last.values, last.unit))
            case Operator():
                right, left = stack.pop(), stack.pop()
                stack.append(_apply(step, left, right))
            case number:
                stack.append(Series(np.array(number)))
    result = stack.pop()
    return Series(np.where(np.isfinite(result.values), result.values, np.nan), result.unit)


def _apply(operator: Operator, left: Series, right: Series) -> Series:
    """Combine two results. One without a unit counts as being in the other's."""
    if operator is Operator.MULTIPLY and left.unit is not None and right.unit is not None:
        raise ForecastError(Reason.INCOMPATIBLE_UNITS, first=left.unit, second=right.unit)
    first, second, unit = left.values, in_unit(right, left.unit), left.unit or right.unit
    match operator:
        case Operator.ADD:
            return Series(first + second, unit)
        case Operator.SUBTRACT:
            return Series(first - second, unit)
        case Operator.MULTIPLY:
            return Series(first * second, unit)
        case _:
            with np.errstate(divide="ignore", invalid="ignore"):
                # A number divided by something with a unit is in a unit there is no name for
                return Series(np.divide(first, second), unit if right.unit is None else None)


def in_unit(series: Series, unit: str | None) -> Floats:
    """Return values in another unit. Where either has none, they count as being in the same."""
    if series.unit == unit or series.unit is None or unit is None:
        return series.values
    converter = STATISTIC_UNIT_TO_UNIT_CONVERTER.get(series.unit)
    if converter is None or unit not in converter.VALID_UNITS:
        raise ForecastError(Reason.INCOMPATIBLE_UNITS, first=unit, second=series.unit)
    convert = converter.converter_factory(series.unit, unit)
    return np.array([convert(value) for value in series.values], dtype=np.float64)
