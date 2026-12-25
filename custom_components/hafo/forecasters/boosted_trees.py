"""Learn steps and interactions with many small decision trees."""

from dataclasses import dataclass, replace

import numpy as np
from numpy.typing import NDArray

from custom_components.hafo.calendar import HOURS_PER_DAY, Floats

from .base import Forecast, Problem
from .features import continue_from_latest, recency, rolling_mean, usual_at_hour, usual_level
from .quantiles import quantiles_from_errors
from .spikes import without_spikes

LOOKBACK_DAYS = 365
HALF_LIFE_DAYS = 90.0
TREES = 100
DEPTH = 4
LEARNING_RATE = 0.1
BINS = 32
# Keeps the values of trees small that few hours speak for
PENALTY = 20.0
# The share of hours each tree sees, which keeps the trees different from each other
SAMPLE = 0.6

type Bins = NDArray[np.int64]


@dataclass(frozen=True)
class BoostedTrees:
    """Small trees fitted one after another, each to what the ones before it got wrong."""

    days: int
    min_days: int = 21

    @property
    def history_hours(self) -> int:
        """Return how many past hours are used."""
        return LOOKBACK_DAYS * HOURS_PER_DAY

    @property
    def horizon(self) -> int:
        """Return how many hours are forecast."""
        return self.days * HOURS_PER_DAY

    def forecast(self, problem: Problem) -> Forecast:
        """Forecast the hours after the problem's history."""
        problem = replace(problem, output=without_spikes(problem.output))
        known, output = problem.known, problem.output[problem.known]
        bins = np.stack([_into_bins(row, known) for row in _features(problem)])
        weights = recency(problem, known, HALF_LIFE_DAYS)
        fitted: Floats = np.full(len(problem.calendar), np.average(output, weights=weights), dtype=np.float64)
        random = np.random.default_rng(0)
        for _ in range(TREES):
            sampled = weights * (random.random(len(known)) < SAMPLE)
            fitted += LEARNING_RATE * _tree(bins, known, (output - fitted[known]) * sampled, sampled)
        values = continue_from_latest(fitted, problem)
        return Forecast(values, quantiles_from_errors(values, fitted[: problem.origin], problem))


def _features(problem: Problem) -> list[Floats]:
    """Return a row for everything the trees can ask about."""
    calendar = problem.calendar
    return [
        calendar.hour.astype(np.float64),
        calendar.weekend.astype(np.float64),
        usual_at_hour(problem),
        usual_level(problem),
        *(part for row in problem.inputs for part in (row, rolling_mean(row, 3), rolling_mean(row, HOURS_PER_DAY))),
    ]


def _into_bins(row: Floats, known: NDArray[np.int64]) -> Bins:
    """Return which of ``BINS`` ranges, with as many past hours each, every hour is in. Unknown ones are in the last."""
    seen = row[known][np.isfinite(row[known])]
    edges = np.unique(np.quantile(seen, np.linspace(0, 1, BINS)[1:-1])) if len(seen) else np.empty(0)
    return np.searchsorted(edges, row, side="right")


def _tree(bins: Bins, known: NDArray[np.int64], error: Floats, weights: Floats) -> Floats:
    """Return the value in every hour of the tree that best explains a weighted error in the known ones.

    The tree asks the same question of every hour at each level, which is
    whether a feature is above one of its bins.
    """
    count = len(bins)
    # The place of each known hour's bins in a table of every feature's bins
    cells = bins[:, known] + np.arange(count)[:, None] * BINS
    leaf = np.zeros(bins.shape[1], dtype=np.int64)
    for level in range(DEPTH):
        shape = (1 << level, count, BINS)
        places = (cells + leaf[known] * count * BINS).ravel()
        below, mass = (
            np.bincount(places, np.tile(values, count), np.prod(shape)).reshape(shape).cumsum(axis=2)
            for values in (error, weights)
        )
        above, rest = below[:, :, -1:] - below, mass[:, :, -1:] - mass
        gain = (below**2 / (mass + PENALTY) + above**2 / (rest + PENALTY)).sum(axis=0)[:, :-1]
        feature, cut = divmod(int(gain.argmax()), BINS - 1)
        leaf = leaf * 2 + (bins[feature] > cut)
    values = np.bincount(leaf[known], error, 1 << DEPTH) / (np.bincount(leaf[known], weights, 1 << DEPTH) + PENALTY)
    return values[leaf]
