"""Tests for bringing inputs together over the past and the hours to forecast."""

from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
import numpy as np
import pytest

from custom_components.hafo.calendar import Calendar, Floats, epoch_hour, hour_time
from custom_components.hafo.history import Series
from custom_components.hafo.inputs import KnownInput, async_get_inputs

from .recorder import NOW

START = epoch_hour(NOW)
PAST = 24 * 4
HISTORY = {
    # The same at every hour, so that is the usual pattern as well
    "sensor.flat": Series(np.full(PAST, 5.0), "kW"),
    "sensor.rising": Series(np.arange(PAST, dtype=np.float64), "kW"),
    "sensor.energy": Series(np.full(PAST, 3.0), "kWh"),
    "sensor.new": Series(np.concatenate([np.full(PAST - 2, np.nan), [7000, 7000]]), "W"),
}


@pytest.fixture(autouse=True)
def published(hass: HomeAssistant) -> None:
    """Give two of the sensors a forecast, and others with one for a part of the time."""

    def publish(name: str, first: float, value: float, unit: str) -> None:
        points = [{"time": hour_time(START) + timedelta(hours=first + hour), "value": value} for hour in range(2)]
        attributes: dict[str, Any] = {"forecast": points, "unit_of_measurement": unit}
        hass.states.async_set(name, "1", {**attributes, "interpolation_mode": "previous"})

    publish("sensor.rising", 0, 1000, "W")
    publish("sensor.today", 0, 7, "kW")
    publish("sensor.tomorrow", 1, 8000, "W")
    publish("sensor.half_past", 1.5, 4, "kW")
    publish("sensor.late", 1.75, 4, "kW")
    publish("sensor.outdoor", 0, 20, "°C")
    publish("sensor.energy", 0, 9, "kW")


async def _known(hass: HomeAssistant, *equations: str) -> tuple[KnownInput | None, dict[str, str | None]]:
    calendar = Calendar.build(START - PAST, PAST + 4)
    found, errors = await async_get_inputs(hass, [list(equations)], HISTORY, calendar, START)
    return (found[0] if found else None), {name: error.translation_key for name, error in errors.items()}


async def _row(hass: HomeAssistant, *equations: str) -> tuple[Floats | None, dict[str, str | None]]:
    known, errors = await _known(hass, *equations)
    return known and known.row, errors


@pytest.mark.parametrize(
    ("equations", "expected"),
    [
        pytest.param(["sensor.flat"], [5, 5, 5, 5], id="usual-pattern"),
        pytest.param(["sensor.rising + 0"], [1, 1], id="its-own"),
        pytest.param(["sensor.flat - sensor.rising"], [4, 4], id="one-of-its-entities-has-none"),
        pytest.param(["sensor.energy"], [3, 3, 3, 3], id="its-own-is-of-something-else"),
        pytest.param(["sensor.flat", "sensor.today"], [7, 7, 5, 5], id="another"),
        pytest.param(["sensor.flat", "sensor.energy"], [9, 9, 5, 5], id="another-with-history-of-something-else"),
        pytest.param(["sensor.today", "sensor.flat"], [7, 7, 5, 5], id="in-any-order"),
        pytest.param(["sensor.flat", "sensor.today", "sensor.tomorrow"], [7, 7, 8, 5], id="fills-in"),
        pytest.param(["sensor.flat", "sensor.half_past", "sensor.tomorrow"], [5, 6, 4, 4], id="share-an-hour"),
        pytest.param(["sensor.flat", "sensor.half_past + sensor.tomorrow"], [5, 12, 12, 5], id="only-where-both-do"),
        pytest.param(["sensor.rising", "sensor.tomorrow"], [1, 1, 8], id="its-own-first"),
        pytest.param(["sensor.tomorrow - 1000", "sensor.rising"], [1, 7, 7], id="its-own-last"),
    ],
)
async def test_the_hours_to_forecast(hass: HomeAssistant, equations: list[str], expected: list[float]) -> None:
    """They come from the first forecast that covers them, and follow the usual pattern after that."""
    row, errors = await _row(hass, *equations)
    assert errors == {}
    assert row is not None
    assert len(row) == PAST + 4
    assert row[PAST:][: len(expected)].tolist() == pytest.approx(expected)


@pytest.mark.parametrize(
    ("equations", "expected"),
    [
        pytest.param(["sensor.flat"], [None] * 4, id="usual-pattern"),
        pytest.param(["sensor.flat - sensor.rising"], [0, 0, None, None], id="one-of-its-entities-has-none"),
        pytest.param(["sensor.energy"], [None] * 4, id="its-own-is-of-something-else"),
        pytest.param(["sensor.flat", "sensor.today", "sensor.tomorrow"], [1, 1, 2, None], id="fills-in"),
        pytest.param(["sensor.flat", "sensor.late", "sensor.tomorrow"], [None, 2, 1, 1], id="most-of-an-hour"),
    ],
)
async def test_which_equation_tells_an_hour(
    hass: HomeAssistant, equations: list[str], expected: list[int | None]
) -> None:
    """It is the one that most of the hour is from, and none where the input follows its usual pattern."""
    known, _ = await _known(hass, *equations)
    assert known is not None
    assert known.sources == tuple(None if index is None else equations[index] for index in expected)


async def test_the_past_of_an_input_with_a_forecast_is_what_it_was(hass: HomeAssistant) -> None:
    """Without one, it is what the pattern would have said."""
    row, _ = await _row(hass, "sensor.rising")
    assert row is not None
    assert row[PAST - 3 : PAST].tolist() == [PAST - 3, PAST - 2, PAST - 1]
    hass.states.async_remove("sensor.rising")
    known, _ = await _known(hass, "sensor.rising")
    assert known is not None
    assert known.row[PAST - 1] == PAST - 1 - 48 - 12
    assert known.past[PAST - 1] == PAST - 1


async def test_the_past_comes_from_the_first_that_knows_it(hass: HomeAssistant) -> None:
    """A sensor that replaced another one can count with the history of both."""
    row, errors = await _row(hass, "sensor.new", "sensor.flat", "sensor.today")
    assert errors == {}
    assert row is not None
    assert row[PAST - 4 :].tolist() == [5000, 5000, 7000, 7000, 7000, 7000, 5000, 5000]


@pytest.mark.parametrize(
    ("equation", "reason"),
    [
        ("sensor.gone", "nothing_known"),
        ("sensor.flat + sensor.today + sensor.gone", "nothing_known"),
        ("sensor.today -", "equation_unfinished"),
        ("sensor.today + sensor.outdoor", "incompatible_units"),
        ("sensor.outdoor", "incompatible_units"),
    ],
)
async def test_an_input_does_without_what_cannot_be_used(hass: HomeAssistant, equation: str, reason: str) -> None:
    """The weather can be late to load, and the others still count."""
    row, errors = await _row(hass, "sensor.flat", equation, "sensor.tomorrow")
    assert errors == {equation: reason}
    assert row is not None
    assert row[PAST:].tolist() == pytest.approx([5, 8, 8, 5])


@pytest.mark.parametrize(
    ("equations", "expected"),
    [
        (["sensor.today", "sensor.tomorrow"], {"sensor.today": "input_without_history"}),
        (["sensor.gone"], {"sensor.gone": "nothing_known"}),
    ],
)
async def test_an_input_without_history_is_left_out(
    hass: HomeAssistant, equations: list[str], expected: dict[str, str]
) -> None:
    """There is nothing to learn from it."""
    assert await _row(hass, *equations) == (None, expected)
