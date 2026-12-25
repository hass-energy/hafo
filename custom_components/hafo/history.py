"""Hourly history of equations from the recorder."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
import math
from types import MappingProxyType
from typing import Any, NamedTuple, Self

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
from .const import CONF_ADVANCED, CONF_HIGHEST, CONF_LOWEST
from .equation import Entity, EquationSyntaxError, Operator, entities_in, parse
from .errors import ForecastError, Reason
from .stuck import without_stuck_readings


@dataclass(frozen=True)
class Series:
    """The average over each hour, NaN where unknown, and the unit it is in."""

    values: Floats
    unit: str | None = None


class Limits(NamedTuple):
    """The lowest and highest that a result can really be."""

    lowest: float = -math.inf
    highest: float = math.inf

    @classmethod
    def from_settings(cls, settings: Mapping[str, Any]) -> Self:
        """Return the limits a forecast's settings have for its outputs."""
        advanced = settings[CONF_ADVANCED]
        return cls(advanced.get(CONF_LOWEST, -math.inf), advanced.get(CONF_HIGHEST, math.inf))


async def async_get_history(
    hass: HomeAssistant,
    equations: Iterable[str],
    start: int,
    length: int,
    limits: Mapping[str, Limits] = MappingProxyType({}),
) -> dict[str, Series | ForecastError]:
    """Return each equation's result over ``length`` hours from the epoch hour ``start``, or why it has none.

    A result outside its equation's limits is a fault, and counts as unknown.
    """
    entities: dict[str, tuple[str, ...] | ForecastError] = {}
    for equation in equations:
        try:
            entities[equation] = entities_in(equation)
        except EquationSyntaxError as error:
            entities[equation] = ForecastError(error.fault, text=error.text)
    used = {entity_id for found in entities.values() if isinstance(found, tuple) for entity_id in found}
    history = await get_instance(hass).async_add_executor_job(_read_statistics, hass, used, start, length)

    results: dict[str, Series | ForecastError] = {}
    for equation, found in entities.items():
        try:
            results[equation] = (
                found
                if isinstance(found, ForecastError)
                else _within(limits.get(equation, Limits()), equation, evaluate(equation, history))
            )
        except ForecastError as error:
            results[equation] = error
    return results


def _within(limits: Limits, equation: str, series: Series) -> Series:
    """Return an equation's result without what is outside its limits."""
    real = (series.values >= limits.lowest) & (series.values <= limits.highest)
    if np.isfinite(series.values).any() and not real.any():
        raise ForecastError(Reason.OUTSIDE_LIMITS, entity=equation)
    return Series(np.where(real, series.values, np.nan), series.unit)


def _read_statistics(hass: HomeAssistant, entity_ids: set[str], start: int, length: int) -> dict[str, Series]:
    """Return the history of each entity that has any, without readings it was stuck on."""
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
        history[entity_id] = Series(without_stuck_readings(values), unit)
    return history


def evaluate(equation: str, history: Mapping[str, Series]) -> Series:
    """Return an equation's result, unknown in the hours any of its entities is."""
    stack: list[Series] = []
    for step in parse(equation):
        match step:
            case Entity(entity_id):
                if entity_id not in history or not np.isfinite(history[entity_id].values).any():
                    raise ForecastError(Reason.NO_HISTORY, entity=entity_id)
                stack.append(history[entity_id])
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
    first, second, unit = left.values, right.values, left.unit or right.unit
    if left.unit is not None and right.unit is not None:
        if operator is Operator.MULTIPLY:
            raise ForecastError(Reason.INCOMPATIBLE_UNITS, first=left.unit, second=right.unit)
        second = _convert(right, left.unit)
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


def _convert(series: Series, unit: str) -> Floats:
    """Return values in another unit."""
    if series.unit == unit:
        return series.values
    converter = STATISTIC_UNIT_TO_UNIT_CONVERTER.get(series.unit)
    if converter is None or unit not in converter.VALID_UNITS:
        raise ForecastError(Reason.INCOMPATIBLE_UNITS, first=unit, second=str(series.unit))
    convert = converter.converter_factory(series.unit, unit)
    return np.array([convert(value) for value in series.values], dtype=np.float64)
