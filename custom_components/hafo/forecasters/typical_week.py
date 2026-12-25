"""Average what usually happens at each time of the week."""

from dataclasses import dataclass

import numpy as np

from custom_components.hafo.calendar import HOURS_PER_DAY

from .base import Forecast, Forecaster, Problem
from .quantiles import quantiles_of
from .spikes import without_spikes

HALF_LIFE_DAYS = 21.0
# How much an hour on a weekday says about a weekend, and the other way around
OTHER_DAY_WEIGHT = 0.3


@dataclass(frozen=True)
class TypicalWeek(Forecaster):
    """Forecast each hour as the average at that time of day, counting recent and like days most."""

    forecast_type = "typical_week"
    lookback_days = 180

    def forecast(self, problem: Problem) -> Forecast:
        """Forecast the hours after the problem's history."""
        hour, weekend = problem.calendar.hour, problem.calendar.weekend
        past = np.flatnonzero(np.isfinite(problem.output))
        ahead = np.arange(problem.origin, len(problem.calendar))[:, None]
        likeness = np.where(weekend[ahead] == weekend[past], 1.0, OTHER_DAY_WEIGHT)
        recency = np.exp2((past - problem.origin) / (HALF_LIFE_DAYS * HOURS_PER_DAY))
        weight = (hour[ahead] == hour[past]) * likeness * recency
        total = weight.sum(axis=1)
        output = without_spikes(problem.output)[past]
        values = np.divide(weight @ output, total, out=np.full(len(ahead), np.nan), where=total > 0)
        return Forecast(values, np.column_stack([quantiles_of(output[row > 0], row[row > 0]) for row in weight]))
