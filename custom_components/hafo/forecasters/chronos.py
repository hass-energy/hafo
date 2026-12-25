"""Forecast with a network that has already learned from many other series."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from custom_components.hafo.calendar import HOURS_PER_DAY

from .base import QUANTILES, Forecast, Problem
from .network import LEVELS, MAX_HORIZON, Weights, forecast_quantiles

# A forecast stays in the range the output was in over this long
LOOKBACK_DAYS = 365
# What the network is shown. More than four weeks took longer and was no more accurate.
CONTEXT_DAYS = 28
# The network does better on an hourly series when each hour is shown to it as four steps
STEPS_PER_HOUR = 4

_EDGES = np.concatenate([[0.0], LEVELS, [1.0]])
# The share of outcomes nearest to each level, which averages the levels into an expected value
_SHARES = (_EDGES[2:] - _EDGES[:-2]) / (_EDGES[2:] - _EDGES[:-2]).sum()
# Which of the levels are those of the likely range
_RANGE = np.searchsorted(LEVELS, tuple(QUANTILES.values()))


@dataclass(frozen=True)
class Chronos3:
    """Forecast with Chronos-3, whose weights are in a file."""

    days: int
    path: Path
    min_days: int = 3

    @property
    def history_hours(self) -> int:
        """Return how many past hours are used."""
        return LOOKBACK_DAYS * HOURS_PER_DAY

    @property
    def horizon(self) -> int:
        """Return how many hours are forecast."""
        return self.days * HOURS_PER_DAY

    def forecast(self, problem: Problem) -> Forecast:
        """Forecast the hours after the problem's history, within the range the output has been seen in."""
        steps = min(STEPS_PER_HOUR, MAX_HORIZON // self.horizon)
        output = np.concatenate([problem.output, np.full(self.horizon, np.nan)])
        series = np.repeat(np.vstack([output, problem.inputs]), steps, axis=1)
        first = max(problem.origin - CONTEXT_DAYS * HOURS_PER_DAY, 0)
        past, future = np.split(series[:, first * steps :], [(problem.origin - first) * steps], axis=1)

        weights = Weights(self.path)
        levels = forecast_quantiles(weights, past, future)
        # Upside down the answer should be the same, so averaging both cancels some error. Not for an output that rests
        # at zero, such as solar power, which upside down is like nothing the network has seen.
        if np.fmin.reduce(problem.output[first:]) != 0:
            levels = (levels - forecast_quantiles(weights, -past, -future)[::-1]) / 2
        seen = problem.output[problem.known]
        hourly = np.clip(levels.reshape(len(LEVELS), self.horizon, steps).mean(axis=2), seen.min(), seen.max())
        return Forecast(_SHARES @ hourly, hourly[_RANGE])
