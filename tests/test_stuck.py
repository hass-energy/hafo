"""Tests for finding readings that only repeat a value."""

import numpy as np
import pytest

from custom_components.hafo.calendar import Floats
from custom_components.hafo.stuck import without_stuck_readings

LENGTH = 24 * 150
HOUR = np.arange(LENGTH) % 24


def _temperature() -> Floats:
    return 20 + 5 * np.sin(2 * np.pi * HOUR / 24) + np.random.default_rng(0).normal(size=LENGTH)


def _solar() -> Floats:
    clouds = np.repeat(np.random.default_rng(0).uniform(0.3, 1, LENGTH // 24), 24)
    return np.maximum(np.sin((HOUR - 6) / 12 * np.pi), 0).round(6) * clouds


def _rain() -> Floats:
    """Return rain that falls for a few hours every week or two."""
    random = np.random.default_rng(0)
    rain = np.zeros(LENGTH)
    for start in np.cumsum(random.integers(80, 300, 20)):
        rain[start : start + 5] = random.uniform(0.1, 5, len(rain[start : start + 5]))
    return rain


@pytest.mark.parametrize("series", [pytest.param(_temperature(), id="temperature"), pytest.param(_solar(), id="solar")])
@pytest.mark.parametrize("stuck_at", [pytest.param(3.147, id="value"), pytest.param(0.0, id="zero")])
def test_a_long_repeat_is_left_out(series: Floats, stuck_at: float) -> None:
    """Days of one unchanging reading are unknown, and nothing else changes."""
    stuck = slice(1000, 1000 + 24 * 8)
    readings = series.copy()
    readings[stuck] = stuck_at

    cleaned = without_stuck_readings(readings)

    assert np.isnan(cleaned[stuck]).all()
    # Still hours right beside the repeat, such as a night of zeros, can't be told apart from it
    beside = np.zeros(LENGTH, dtype=np.bool_)
    beside[1000 - 14 : 1000 + 24 * 8 + 14] = True
    np.testing.assert_array_equal(cleaned[~beside], series[~beside])


def _air_conditioner(days: int, *, skipped: float) -> Floats:
    """Return the power of an air conditioner that is used on most of some days, and then off."""
    random = np.random.default_rng(0)
    power = np.zeros(LENGTH)
    for day in np.flatnonzero(random.random(days) >= skipped):
        start = day * 24 + random.integers(11, 15)
        power[start : start + random.integers(3, 9)] = random.uniform(0.5, 2.5)
    return power


@pytest.mark.parametrize(
    "series",
    [
        pytest.param(_temperature(), id="always-moving"),
        pytest.param(_solar(), id="still-every-night"),
        pytest.param(_rain(), id="still-for-weeks"),
        pytest.param((np.arange(LENGTH) // 100 % 2).astype(np.float64), id="on-and-off-for-days"),
        pytest.param(np.where(np.arange(LENGTH) % 1000 == 0, 1.0, 0.0), id="hardly-ever-moves"),
        pytest.param(_air_conditioner(100, skipped=0.2), id="off-for-a-season"),
        pytest.param(_air_conditioner(80, skipped=0.0), id="off-for-a-season-after-daily-use"),
        pytest.param(np.full(LENGTH, 5.0), id="constant"),
        pytest.param(np.full(LENGTH, np.nan), id="unknown"),
    ],
)
def test_normal_stillness_is_kept(series: Floats) -> None:
    """A sensor that is often still isn't mistaken for a stuck one."""
    np.testing.assert_array_equal(without_stuck_readings(series), series)


def test_a_short_history_is_kept() -> None:
    """A few weeks don't tell a fault from an air conditioner that isn't needed."""
    readings = _solar()[-24 * 60 :]
    readings[200:500] = 0.0
    np.testing.assert_array_equal(without_stuck_readings(readings), readings)


def test_the_readings_given_are_not_modified() -> None:
    """The cleaned series is a new one."""
    readings = _temperature()
    readings[500:700] = 1.0
    before = readings.copy()
    without_stuck_readings(readings)
    np.testing.assert_array_equal(readings, before)
