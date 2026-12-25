"""What helps to explain the outputs, over the past and the hours to forecast."""

from collections.abc import Iterable, Mapping, Sequence
from contextlib import suppress
from typing import TypedDict

from homeassistant.core import HomeAssistant
import numpy as np

from .calendar import Calendar, Floats
from .equation import EquationSyntaxError, entities_in
from .errors import ForecastError, Reason
from .forecasters.features import input_row
from .history import Series, evaluate, in_unit
from .published import async_get_forecasts


class Input(TypedDict):
    """An input, as it is in the settings."""

    equation: str
    forecasts: list[str]
    """Equations for what it is going to be. Each fills in the hours that the ones before it don't cover."""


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
    the epoch hour ``start``. An input is left out when its own equation can't
    be used, and does without a forecast that can't.
    """
    publishing = entities_used(equation for item in inputs for equation in (item["equation"], *item["forecasts"]))
    ahead = calendar.start + len(calendar) - start
    forecasts = await async_get_forecasts(hass, publishing, start, ahead)
    rows: list[Floats] = []
    errors: dict[str, ForecastError] = {}
    for item in inputs:
        try:
            past = evaluate(item["equation"], history)
        except ForecastError as error:
            errors[item["equation"]] = error
            continue
        if not item["forecasts"]:
            rows.append(_with_own_forecasts(item["equation"], history, forecasts, calendar))
            continue
        future = np.full(ahead, np.nan)
        for equation in item["forecasts"]:
            try:
                found = in_unit(evaluate(equation, forecasts, Reason.NO_FORECAST), past.unit)
            except ForecastError as error:
                errors[equation] = error
            else:
                future = np.where(np.isfinite(future), future, found)
        rows.append(input_row(past.values, future, calendar))
    return rows, errors


def _with_own_forecasts(
    equation: str, history: Mapping[str, Series], forecasts: Mapping[str, Series], calendar: Calendar
) -> Floats:
    """Return an equation over the past and the hours to forecast, going by what its entities publish.

    An entity without a forecast follows its usual pattern, and the others
    still count with theirs.
    """
    rows: dict[str, Series] = {}
    for entity_id in entities_in(equation):
        known = history[entity_id]
        future = np.full(len(calendar) - len(known.values), np.nan)
        if entity_id in forecasts:
            # The power that a sensor of energy publishes isn't a forecast of itself
            with suppress(ForecastError):
                future = in_unit(forecasts[entity_id], known.unit)
        rows[entity_id] = Series(input_row(known.values, future, calendar), known.unit)
    return evaluate(equation, rows).values
