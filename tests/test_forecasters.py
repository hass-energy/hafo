"""Tests for the forecasters."""

from collections.abc import Iterator
from datetime import datetime
from zoneinfo import ZoneInfo

from homeassistant.util import dt as dt_util
import numpy as np
import pytest

from custom_components.hafo.calendar import Calendar, epoch_hour
from custom_components.hafo.forecasters import HistoricalShift, Problem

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

    values = shift.forecast(Problem(calendar, clock[: shift.history_hours]))

    assert len(values) == 7 * 24
    assert np.count_nonzero(values != clock[shift.history_hours :]) == skipped


def test_shift_leaves_out_hours_without_a_reading() -> None:
    """A gap in the past is a gap in the forecast."""
    shift = HistoricalShift(1)
    output = np.arange(shift.history_hours, dtype=np.float64)
    output[6] = np.nan
    values = shift.forecast(Problem(Calendar.build(495_000, shift.history_hours + shift.horizon), output))
    np.testing.assert_array_equal(values, output[1:])
