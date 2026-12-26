"""What helps to explain the outputs, over the past and the hours to forecast."""

from collections.abc import Iterable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass
from itertools import chain

from homeassistant.core import HomeAssistant
import numpy as np
from numpy.typing import NDArray

from .calendar import Calendar, Floats
from .equation import EquationSyntaxError, entities_in
from .errors import ForecastError, Reason
from .forecasters.features import input_row
from .history import Series, evaluate, in_unit
from .published import READS_PER_HOUR, async_get_forecasts, hourly_averages

type Indices = NDArray[np.int64]

type Input = list[str]
"""Equations for the same thing, as in the settings. Each tells what it was, what it is going to be, or both.

Where several know the same time, the first of them counts.
"""


def entities_used(equations: Iterable[str]) -> set[str]:
    """Return every entity that equations use, leaving out equations that can't be read."""
    entities: set[str] = set()
    for equation in equations:
        with suppress(EquationSyntaxError):
            entities.update(entities_in(equation))
    return entities


@dataclass(frozen=True)
class KnownInput:
    """What is known of an input, over the past and the hours to forecast.

    Attributes:
        row: What a forecaster learns from, over both.
        past: What the input was in each past hour.
        sources: The equation that tells most of each hour to forecast, or None where the usual pattern does.
        unit: The unit of the values.

    """

    row: Floats
    past: Floats
    sources: tuple[str | None, ...]
    unit: str | None


async def async_get_inputs(
    hass: HomeAssistant, inputs: Sequence[Input], history: Mapping[str, Series], calendar: Calendar, start: int
) -> tuple[list[KnownInput], dict[str, ForecastError]]:
    """Return what is known of each input over the hours of a calendar, and why some equations can't be used.

    The history of their entities ends where the hours to forecast begin, at
    the epoch hour ``start``. An input is left out when nothing tells what it
    was, and does without an equation that can't be used.
    """
    ahead = calendar.start + len(calendar) - start
    forecasts = await async_get_forecasts(hass, entities_used(chain.from_iterable(inputs)), start, ahead)
    errors: dict[str, ForecastError] = {}
    known = [_bring_together(equations, history, forecasts, calendar, errors) for equations in inputs]
    return [item for item in known if item is not None], errors


def _bring_together(
    equations: Input,
    history: Mapping[str, Series],
    forecasts: Mapping[str, Series],
    calendar: Calendar,
    errors: dict[str, ForecastError],
) -> KnownInput | None:
    """Return what the equations of an input tell, if any tells its past, and add why some can't be used."""
    found_past: dict[str, Series] = {}
    found_ahead: dict[str, Series] = {}
    for equation in equations:
        try:
            _look_up(equation, (history, found_past), (forecasts, found_ahead))
        except ForecastError as error:
            errors[equation] = error
    if not found_past:
        errors.setdefault(equations[0], ForecastError(Reason.INPUT_WITHOUT_HISTORY, entity=equations[0]))
        return None
    unit = next(iter(found_past.values())).unit
    past, misfits = _in_one_unit(found_past, unit)
    ahead, other_misfits = _in_one_unit(found_ahead, unit)
    # A sensor of energy can publish a forecast of power, and then only one of the two is of this input
    useful = past.keys() | ahead.keys()
    errors.update({name: error for name, error in {**misfits, **other_misfits}.items() if name not in useful})
    was, _ = _first_known(past.values())
    if any(np.isfinite(values).any() for values in ahead.values()):
        reads, source = _first_known(ahead.values())
        # Averaged last, so that forecasts which each cover a part of an hour share it
        row = input_row(was, hourly_averages(reads), calendar)
        names, told_by = list(ahead), _most_of_each_hour(source, len(ahead))
    else:
        usual = [_with_own_forecasts(name, history, forecasts, calendar) for name in past]
        row, source = _first_known([in_unit(series, unit) for series, _ in usual])
        names, source = list(past), source[len(was) :]
        has_forecast = np.stack([hours for _, hours in usual])
        told_by = np.where(has_forecast[source, np.arange(len(source))], source, -1)
    return KnownInput(row, was, tuple(names[index] if index >= 0 else None for index in told_by), unit)


def _look_up(equation: str, *places: tuple[Mapping[str, Series], dict[str, Series]]) -> None:
    """Add an equation's result to what is found in each place that knows its entities, or raise when none does."""
    errors: list[ForecastError] = []
    for known, found in places:
        try:
            found[equation] = evaluate(equation, known)
        except ForecastError as error:
            errors.append(error)
    if len(errors) == len(places):
        for error in errors:
            if error.translation_key != Reason.NO_HISTORY:
                raise error
        raise ForecastError(Reason.NOTHING_KNOWN, entity=equation)


def _in_one_unit(found: Mapping[str, Series], unit: str | None) -> tuple[dict[str, Floats], dict[str, ForecastError]]:
    """Return the values of each equation in a unit, and why some have none in it."""
    values: dict[str, Floats] = {}
    errors: dict[str, ForecastError] = {}
    for equation, series in found.items():
        try:
            values[equation] = in_unit(series, unit)
        except ForecastError as error:
            errors[equation] = error
    return values, errors


def _first_known(rows: Iterable[Floats]) -> tuple[Floats, Indices]:
    """Return the first known value at each time, and the position of the row it is from, -1 where none is known."""
    table = np.stack(list(rows))
    known = np.isfinite(table)
    first = known.argmax(axis=0)
    return table[first, np.arange(table.shape[1])], np.where(known.any(axis=0), first, -1)


def _most_of_each_hour(source: Indices, count: int) -> Indices:
    """Return which of ``count`` rows most of an hour's reads are from, -1 where none is."""
    reads = (source.reshape(-1, READS_PER_HOUR)[:, :, None] == np.arange(count)).sum(axis=1)
    return np.where(reads.any(axis=1), reads.argmax(axis=1), -1)


def _with_own_forecasts(
    equation: str, history: Mapping[str, Series], forecasts: Mapping[str, Series], calendar: Calendar
) -> tuple[Series, NDArray[np.bool_]]:
    """Return an equation over the past and the hours to forecast, and in which of those a forecast has a part.

    An entity without one follows its usual pattern, and the others still
    count with theirs.
    """
    rows: dict[str, Series] = {}
    forecast: list[NDArray[np.bool_]] = []
    for entity_id in entities_in(equation):
        known = history[entity_id]
        future = np.full(len(calendar) - len(known.values), np.nan)
        if entity_id in forecasts:
            # The power that a sensor of energy publishes isn't a forecast of itself
            with suppress(ForecastError):
                future = hourly_averages(in_unit(forecasts[entity_id], known.unit))
        forecast.append(np.isfinite(future))
        rows[entity_id] = Series(input_row(known.values, future, calendar), known.unit)
    return evaluate(equation, rows), np.any(forecast, axis=0)
