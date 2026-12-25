"""Local time of an hourly grid."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from homeassistant.util import dt as dt_util
import numpy as np
from numpy.typing import NDArray

SECONDS_PER_HOUR = 3600
HOURS_PER_DAY = 24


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

    def days_before(self, index: int, days: int) -> int:
        """Return the hour at the same wall-clock time ``days`` earlier, which is negative before the first hour."""
        return epoch_hour(self.times[index] - timedelta(days=days)) - self.start


type Floats = NDArray[np.float64]
"""Hourly values, NaN where unknown."""
