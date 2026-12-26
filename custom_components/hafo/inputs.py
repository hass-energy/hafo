"""What helps to explain the outputs, over the past and the hours to forecast."""

from collections.abc import Iterable, Mapping, Sequence
from contextlib import suppress
from itertools import chain

from homeassistant.core import HomeAssistant
import numpy as np

from .calendar import Calendar, Floats
from .equation import EquationSyntaxError, entities_in
from .errors import ForecastError, Reason
from .forecasters.features import input_row
from .history import Series, evaluate, in_unit
from .published import async_get_forecasts, hourly_averages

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


async def async_get_rows(
    hass: HomeAssistant, inputs: Sequence[Input], history: Mapping[str, Series], calendar: Calendar, start: int
) -> tuple[list[Floats], dict[str, ForecastError]]:
    """Return each input over the hours of a calendar, and why some of their equations can't be used.

    The history of their entities ends where the hours to forecast begin, at
    the epoch hour ``start``. An input is left out when nothing tells what it
    was, and does without an equation that can't be used.
    """
    ahead = calendar.start + len(calendar) - start
    forecasts = await async_get_forecasts(hass, entities_used(chain.from_iterable(inputs)), start, ahead)
    rows: list[Floats] = []
    errors: dict[str, ForecastError] = {}
    for equations in inputs:
        past: dict[str, Series] = {}
        future: dict[str, Series] = {}
        for equation in equations:
            try:
                _look_up(equation, (history, past), (forecasts, future))
            except ForecastError as error:
                errors[equation] = error
        if not past:
            errors.setdefault(equations[0], ForecastError(Reason.INPUT_WITHOUT_HISTORY, entity=equations[0]))
            continue
        unit = next(iter(past.values())).unit
        was, not_past = _join(past, unit)
        # Averaged last, so that forecasts which each cover a part of an hour share it
        reads, not_future = _join(future, unit)
        will_be = hourly_averages(reads)
        # A sensor of energy can publish a forecast of power, and then only one of the two is of this input
        useful = (past.keys() - not_past.keys()) | (future.keys() - not_future.keys())
        misfits = {**not_past, **not_future}
        errors.update({equation: error for equation, error in misfits.items() if equation not in useful})
        if np.isfinite(will_be).any():
            rows.append(input_row(was, will_be, calendar))
        else:
            usual = {name: _with_own_forecasts(name, history, forecasts, calendar) for name in past}
            rows.append(_join(usual, unit)[0])
    return rows, errors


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


def _join(found: Mapping[str, Series], unit: str | None) -> tuple[Floats, dict[str, ForecastError]]:
    """Return the first known value at each time in a unit, and why some equations have none in it."""
    values: Floats = np.array([])
    errors: dict[str, ForecastError] = {}
    for equation, series in found.items():
        try:
            others = in_unit(series, unit)
        except ForecastError as error:
            errors[equation] = error
        else:
            values = np.where(np.isfinite(values), values, others) if values.size else others
    return values, errors


def _with_own_forecasts(
    equation: str, history: Mapping[str, Series], forecasts: Mapping[str, Series], calendar: Calendar
) -> Series:
    """Return an equation over the past and the hours to forecast, where some of its entities have a forecast.

    An entity without one follows its usual pattern, and the others still
    count with theirs.
    """
    rows: dict[str, Series] = {}
    for entity_id in entities_in(equation):
        known = history[entity_id]
        future = np.full(len(calendar) - len(known.values), np.nan)
        if entity_id in forecasts:
            # The power that a sensor of energy publishes isn't a forecast of itself
            with suppress(ForecastError):
                future = hourly_averages(in_unit(forecasts[entity_id], known.unit))
        rows[entity_id] = Series(input_row(known.values, future, calendar), known.unit)
    return evaluate(equation, rows)
