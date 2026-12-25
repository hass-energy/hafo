"""What every forecaster works from and provides."""

from dataclasses import dataclass
from typing import Final, Protocol

from custom_components.hafo.calendar import Calendar, Floats

# The low end, middle and high end of the likely range, by the share of outcomes expected to be lower
QUANTILES: Final = {"p10": 0.1, "p50": 0.5, "p90": 0.9}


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


@dataclass(frozen=True)
class Forecast:
    """What to expect of an output.

    Attributes:
        values: The average to expect in each hour, NaN where there is no forecast.
        quantiles: A row for each of ``QUANTILES``, NaN where there is no telling.

    """

    values: Floats
    quantiles: Floats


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

    def forecast(self, problem: Problem) -> Forecast:
        """Forecast the hours after the problem's history."""
        ...
