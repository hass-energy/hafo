"""How far the output is likely to be from its forecast."""

import numpy as np

from custom_components.hafo.calendar import HOURS_PER_DAY, Floats

from .base import QUANTILES, Problem

_SHARES = tuple(QUANTILES.values())

# There is no telling what is likely from fewer outcomes than this
MIN_OUTCOMES = 7
# Errors within this many hours of the time of day count for it too
NEARBY_HOURS = 2
# The smallest error to allow for, as a share of the average one
SMALLEST_SIZE = 0.2


def quantiles_from_errors(values: Floats, fitted: Floats, problem: Problem) -> Floats:
    """Return a row for each of ``QUANTILES`` around forecast values, from how far off a forecast of the past was.

    ``fitted`` is that forecast, for every past hour. Errors differ by time of
    day, and most outputs that are high are also further off. So errors are
    compared to the size that is usual at the level that was forecast.
    """
    errors = problem.output - fitted
    known = np.flatnonzero(np.isfinite(errors))
    if len(known) < MIN_OUTCOMES:
        return np.full((len(QUANTILES), len(values)), np.nan)
    errors, level, size = errors[known], fitted[known], np.abs(errors[known])
    middle, usual = level.mean(), size.mean() or 1.0
    spread = ((level - middle) ** 2).sum()
    slope = (level - middle) @ size / spread if spread > 0 else 0.0

    def usual_size(at: Floats) -> Floats:
        return np.maximum(usual + slope * (at - middle), SMALLEST_SIZE * usual)

    relative = errors / usual_size(level)
    hour, ahead = problem.calendar.hour[known], problem.calendar.hour[problem.origin :]
    offsets = np.empty((len(QUANTILES), HOURS_PER_DAY))
    for at in range(HOURS_PER_DAY):
        apart = np.abs(hour - at)
        near = np.minimum(apart, HOURS_PER_DAY - apart) <= NEARBY_HOURS
        offsets[:, at] = np.quantile(relative[near] if near.any() else relative, _SHARES)
    seen = problem.output[np.isfinite(problem.output)]
    return np.clip(values + offsets[:, ahead] * usual_size(values), seen.min(), seen.max())


def quantiles_of(outcomes: Floats, weights: Floats) -> Floats:
    """Return each of ``QUANTILES`` of outcomes that count by their weights."""
    if len(outcomes) < MIN_OUTCOMES:
        return np.full(len(QUANTILES), np.nan)
    return np.quantile(outcomes, _SHARES, weights=weights, method="inverted_cdf").astype(np.float64)
