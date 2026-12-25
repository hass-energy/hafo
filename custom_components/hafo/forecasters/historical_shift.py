"""Repeat what happened some days ago."""

from dataclasses import dataclass
import math

import numpy as np

from custom_components.hafo.calendar import HOURS_PER_DAY
from custom_components.hafo.const import CONF_HISTORY_DAYS

from .base import Forecast, Forecaster, Problem
from .quantiles import quantiles_from_errors


@dataclass(frozen=True)
class HistoricalShift(Forecaster):
    """Forecast each hour as what the output was at the same local time ``days`` earlier."""

    forecast_type = "historical_shift"
    # History that is repeated runs out after as many days as it is from
    days_setting = CONF_HISTORY_DAYS
    # How long to look at how far off repeating was
    lookback_days = 28
    # A spike is only repeated once, and doesn't distort any other hour
    spike_reach = math.inf

    @property
    def history_hours(self) -> int:
        """Return how many past hours are used, with one more for when the clocks change."""
        return (self.lookback_days + self.days) * HOURS_PER_DAY + 1

    def _forecast(self, problem: Problem) -> Forecast:
        """Forecast the hours after the problem's history."""
        source = problem.calendar.days_before(np.arange(len(problem.calendar)), self.days)
        usable = (source >= 0) & (source < problem.origin)
        repeated = np.where(usable, problem.output[np.where(usable, source, 0)], np.nan)
        past, values = repeated[: problem.origin], repeated[problem.origin :]
        return Forecast(values, quantiles_from_errors(values, past, problem))
