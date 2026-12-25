"""Repeat what happened some days ago."""

from dataclasses import dataclass

import numpy as np

from custom_components.hafo.calendar import HOURS_PER_DAY, Floats

from .base import Problem


@dataclass(frozen=True)
class HistoricalShift:
    """Forecast each hour as what the output was at the same local time ``days`` earlier."""

    days: int

    @property
    def history_hours(self) -> int:
        """Return how many past hours are used, with one more for when the clocks change."""
        return self.days * HOURS_PER_DAY + 1

    @property
    def horizon(self) -> int:
        """Return how many hours are forecast, as shifted history runs out after as long as it is shifted by."""
        return self.days * HOURS_PER_DAY

    def forecast(self, problem: Problem) -> Floats:
        """Return the output in each hour to forecast, NaN where there is no forecast."""
        sources = (
            problem.calendar.days_before(hour, self.days) for hour in range(problem.origin, len(problem.calendar))
        )
        return np.array([problem.output[hour] if 0 <= hour < problem.origin else np.nan for hour in sources])
