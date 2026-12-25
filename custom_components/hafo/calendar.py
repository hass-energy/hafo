"""Local time of an hourly grid."""

from dataclasses import dataclass
from datetime import datetime
from functools import cached_property

from homeassistant.util import dt as dt_util
import numpy as np
from numpy.typing import NDArray

SECONDS_PER_HOUR = 3600
HOURS_PER_DAY = 24
SATURDAY = 5


def epoch_hour(time: datetime) -> int:
    """Return the hour a time falls in, in whole hours since the epoch."""
    return int(time.timestamp()) // SECONDS_PER_HOUR


def hour_time(hour: int) -> datetime:
    """Return the start of an epoch hour in local time."""
    return dt_util.as_local(dt_util.utc_from_timestamp(hour * SECONDS_PER_HOUR))


@dataclass(frozen=True)
class Calendar:
    """Local time of each hour in a run of consecutive hours.

    Attributes:
        start: The first hour, in whole hours since the epoch.
        times: The start of each hour.

    """

    start: int
    times: tuple[datetime, ...]

    @classmethod
    def build(cls, start: int, length: int) -> "Calendar":
        """Return the calendar of ``length`` hours from the epoch hour ``start``."""
        return cls(start, tuple(hour_time(start + offset) for offset in range(length)))

    def __len__(self) -> int:
        """Return the number of hours."""
        return len(self.times)

    @cached_property
    def hour(self) -> NDArray[np.int64]:
        """Return the hour of the day of each hour."""
        return np.array([time.hour for time in self.times], dtype=np.int64)

    @cached_property
    def weekend(self) -> NDArray[np.bool_]:
        """Return which hours are on a Saturday or Sunday."""
        return np.array([time.weekday() >= SATURDAY for time in self.times], dtype=np.bool_)

    @cached_property
    def _wall(self) -> NDArray[np.int64]:
        """Return each hour's wall-clock time, in hours since a fixed date."""
        return np.array([time.toordinal() * HOURS_PER_DAY + time.hour for time in self.times], dtype=np.int64)

    @cached_property
    def _index_by_wall(self) -> NDArray[np.int64]:
        """Return the hour that shows each wall-clock time since the first.

        A time the clocks skip reads as the hour before it, and a repeated one
        as its second showing.
        """
        table = np.full(int(self._wall[-1] - self._wall[0]) + 1, -1, dtype=np.int64)
        table[self._wall - self._wall[0]] = np.arange(len(self))
        return np.maximum.accumulate(table)

    def days_before(self, hours: NDArray[np.int64], days: NDArray[np.int64] | int) -> NDArray[np.int64]:
        """Return the hours at the same wall-clock time ``days`` earlier, or -1 before the first hour."""
        wall = self._wall[hours] - self._wall[0] - np.asarray(days) * HOURS_PER_DAY
        return np.where(wall >= 0, self._index_by_wall[np.maximum(wall, 0)], -1)


type Floats = NDArray[np.float64]
"""Hourly values, NaN where unknown."""
