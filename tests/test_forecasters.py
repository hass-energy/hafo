"""Tests for the forecasters."""

from collections.abc import Iterator
from datetime import datetime
from zoneinfo import ZoneInfo

from homeassistant.util import dt as dt_util
import numpy as np
import pytest

from custom_components.hafo.calendar import Calendar, Floats, epoch_hour
from custom_components.hafo.forecasters import QUANTILES, HistoricalShift, Problem

SYDNEY = ZoneInfo("Australia/Sydney")


@pytest.fixture
def sydney() -> Iterator[None]:
    """Use a time zone whose clocks change."""
    dt_util.set_default_time_zone(SYDNEY)
    yield
    dt_util.set_default_time_zone(dt_util.UTC)


@pytest.mark.usefixtures("sydney")
@pytest.mark.parametrize(
    ("now", "skipped"),
    [
        pytest.param(datetime(2026, 6, 15, 12, tzinfo=SYDNEY), 0, id="usual"),
        pytest.param(datetime(2026, 10, 6, 12, tzinfo=SYDNEY), 1, id="clocks-went-forward"),
        pytest.param(datetime(2026, 4, 7, 12, tzinfo=SYDNEY), 0, id="clocks-went-back"),
    ],
)
def test_shift_repeats_readings_at_the_same_local_time(now: datetime, skipped: int) -> None:
    """The clocks changing during the past week moves nothing but the hour they skipped."""
    shift = HistoricalShift(7)
    calendar = Calendar.build(epoch_hour(now) - shift.history_hours, shift.history_hours + shift.horizon)
    clock = np.array([time.hour for time in calendar.times], dtype=np.float64)

    forecast = shift.forecast(Problem(calendar, clock[: shift.history_hours]))
    values = forecast.values

    assert len(values) == 7 * 24
    assert np.count_nonzero(values != clock[shift.history_hours :]) == skipped


def test_shift_leaves_out_hours_without_a_reading() -> None:
    """A gap in the past is a gap in the forecast."""
    shift = HistoricalShift(1)
    output = np.arange(shift.history_hours, dtype=np.float64)
    output[-20] = np.nan
    forecast = shift.forecast(Problem(Calendar.build(495_000, shift.history_hours + shift.horizon), output))
    np.testing.assert_array_equal(forecast.values, output[-24:])
    np.testing.assert_array_equal(np.isnan(forecast.quantiles), np.tile(np.isnan(output[-24:]), (3, 1)))


START = 495_000
HISTORY = 24 * 120
CALENDAR = Calendar.build(START, HISTORY + 48)
RANDOM = np.random.default_rng(0)
# An output that is higher in the evening, and then also harder to forecast
EVENING = np.abs(CALENDAR.hour - 18) <= 2
NOISY = 2.0 + 2.0 * EVENING + (0.1 + 0.4 * EVENING) * RANDOM.normal(size=len(CALENDAR))


def _repeated(output: Floats, quantile: float) -> float:
    """Return the share of hours below a quantile, over two-day forecasts made every other day."""
    shift = HistoricalShift(2)
    below = []
    for origin in range(shift.history_hours, len(output) - shift.horizon, shift.horizon):
        first = origin - shift.history_hours
        calendar = Calendar(START + first, CALENDAR.times[first : origin + shift.horizon])
        rows = shift.forecast(Problem(calendar, output[first:origin])).quantiles
        below.append(output[origin : origin + shift.horizon] < rows[list(QUANTILES.values()).index(quantile)])
    return float(np.mean(below))


@pytest.mark.parametrize("quantile", QUANTILES.values())
def test_the_range_holds_as_often_as_it_says(quantile: float) -> None:
    """An output like its past is below each quantile about as often as it should be."""
    assert _repeated(NOISY, quantile) == pytest.approx(quantile, abs=0.04)


def test_the_range_is_wider_where_the_output_is_harder_to_forecast() -> None:
    """It knows the evening from the rest of the day."""
    forecast = HistoricalShift(2).forecast(Problem(CALENDAR, NOISY[:HISTORY]))
    low, middle, high = forecast.quantiles
    assert (low <= middle).all()
    assert (middle <= high).all()
    evening = EVENING[HISTORY:]
    assert (high - low)[evening].mean() > 3 * (high - low)[~evening].mean()


@pytest.mark.parametrize(
    ("output", "low", "high"),
    [
        pytest.param(np.where(np.arange(HISTORY) % 24 < 12, 0.0, NOISY[:HISTORY]), 0.0, 10.0, id="never-negative"),
        pytest.param(np.full(HISTORY, 3.0), 3.0, 3.0, id="constant"),
    ],
)
def test_the_range_stays_within_what_was_seen(output: Floats, low: float, high: float) -> None:
    """Power that is never negative isn't likely to become it."""
    quantiles = HistoricalShift(2).forecast(Problem(CALENDAR, output)).quantiles
    assert quantiles.min() >= low
    assert quantiles.max() <= high


def test_no_range_without_a_past_to_compare_to() -> None:
    """One day of readings can be repeated, but not how far off that tends to be."""
    output = np.where(np.arange(HISTORY) < HISTORY - 24, np.nan, NOISY[:HISTORY])
    forecast = HistoricalShift(1).forecast(Problem(Calendar(START, CALENDAR.times[: HISTORY + 24]), output))
    assert np.isfinite(forecast.values).all()
    assert np.isnan(forecast.quantiles).all()


def test_hours_that_were_never_compared_use_the_errors_of_all() -> None:
    """Half a day of errors is enough for a range at any time."""
    output = np.where((np.arange(HISTORY) < HISTORY - 24) & (CALENDAR.hour[:HISTORY] > 8), np.nan, NOISY[:HISTORY])
    quantiles = HistoricalShift(1).forecast(Problem(Calendar(START, CALENDAR.times[: HISTORY + 24]), output)).quantiles
    assert np.isfinite(quantiles).all()
