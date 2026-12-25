"""What every forecaster works from and provides."""

from dataclasses import dataclass
from typing import Protocol

from custom_components.hafo.calendar import Calendar, Floats


@dataclass(frozen=True)
class Problem:
    """One forecast to make.

    Attributes:
        calendar: Local time of the past hours and then the hours to forecast.
        output: What the output was in each past hour, NaN where unknown.

    """

    calendar: Calendar
    output: Floats

    @property
    def origin(self) -> int:
        """Return the index of the first hour to forecast."""
        return len(self.output)


class Forecaster(Protocol):
    """A way of forecasting an output."""

    @property
    def history_hours(self) -> int:
        """Return how many past hours are used."""
        ...

    @property
    def horizon(self) -> int:
        """Return how many hours are forecast."""
        ...

    def forecast(self, problem: Problem) -> Floats:
        """Return the output in each hour to forecast, NaN where there is no forecast."""
        ...
