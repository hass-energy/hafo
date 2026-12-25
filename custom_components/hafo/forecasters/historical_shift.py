"""Repeat what happened some days ago."""

from dataclasses import dataclass

import numpy as np

from custom_components.hafo.calendar import HOURS_PER_DAY

from .base import Forecast, Problem
from .quantiles import quantiles_from_errors

# How long to look at how far off repeating was
ERROR_DAYS = 28


@dataclass(frozen=True)
class HistoricalShift:
    """Forecast each hour as what the output was at the same local time ``days`` earlier."""

    days: int
    min_days: int = 0

    @property
    def history_hours(self) -> int:
        """Return how many past hours are used, with one more for when the clocks change."""
        return (ERROR_DAYS + self.days) * HOURS_PER_DAY + 1

    @property
    def horizon(self) -> int:
        """Return how many hours are forecast, as shifted history runs out after as long as it is shifted by."""
        return self.days * HOURS_PER_DAY

    def forecast(self, problem: Problem) -> Forecast:
        """Forecast the hours after the problem's history."""
        source = problem.calendar.days_before(np.arange(len(problem.calendar)), self.days)
        usable = (source >= 0) & (source < problem.origin)
        repeated = np.where(usable, problem.output[np.where(usable, source, 0)], np.nan)
        past, values = repeated[: problem.origin], repeated[problem.origin :]
        return Forecast(values, quantiles_from_errors(values, past, problem))
