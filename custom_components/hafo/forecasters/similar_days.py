"""Average the past days whose inputs looked most like the day ahead."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from custom_components.hafo.calendar import HOURS_PER_DAY, Floats

from .base import QUANTILES, Forecast, Problem
from .features import mean_of_known, rolling_mean
from .quantiles import quantiles_of
from .spikes import without_spikes

LOOKBACK_DAYS = 400
# Days averaged for each day ahead
MATCHES = 20

# How much each difference counts, where 1 is one standard deviation of an input
PROFILE_WEIGHT = 2.0
LEAD_IN_WEIGHT = 1.0
WEEKEND_WEIGHT = 0.7
AGE_DAYS_WEIGHT = 1 / 90
# The share of a past day's hours that need a reading for it to be compared
MIN_READ = 0.75
# The difference taken for an input that isn't known on a past day
UNKNOWN_DIFFERENCE = 1.0
# Keeps a near-perfect match from outweighing all the others
CLOSENESS_FLOOR = 0.3


@dataclass(frozen=True)
class SimilarDays:
    """Forecast each day ahead as a weighted average of the past days most like it."""

    days: int
    min_days: int = 10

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
        inputs = _standardize(problem)
        # A missing hour in a day that is otherwise known is read off the hours around it
        output = np.interp(np.arange(problem.origin), problem.known, without_spikes(problem.output)[problem.known])
        ahead = np.arange(problem.origin, len(problem.calendar)).reshape(-1, HOURS_PER_DAY)
        rows = np.concatenate([_days_like(day, problem, inputs, output) for day in ahead], axis=1)
        return Forecast(rows[0], rows[1:])


def _days_like(day: NDArray[np.int64], problem: Problem, inputs: Floats, output: Floats) -> Floats:
    """Return the average of the past days most like the day whose hours are given, and then a row for each quantile."""
    ago = np.arange(1, len(problem.calendar) // HOURS_PER_DAY + 1)
    past = problem.calendar.days_before(day, ago[:, None])
    outside = (past < 0) | (past >= problem.origin)
    read = np.isfinite(problem.output[np.where(outside, 0, past)]).mean(axis=1)
    compared = ~outside.any(axis=1) & (read >= MIN_READ)
    ago, past = ago[compared], past[compared]
    if not len(ago):
        return np.full((1 + len(QUANTILES), HOURS_PER_DAY), np.nan)

    weekend = problem.calendar.weekend
    other_kind = np.not_equal(weekend[past], weekend[day]).mean(axis=1)
    difference = WEEKEND_WEIGHT * other_kind + AGE_DAYS_WEIGHT * ago
    if len(inputs):
        difference += np.mean([_difference(row, past, day) for row in inputs], axis=0)
    nearest = np.argsort(difference, kind="stable")[:MATCHES]
    weight = 1 / (CLOSENESS_FLOOR + difference[nearest])
    outcomes = output[past[nearest]]
    quantiles = [quantiles_of(at_hour, weight) for at_hour in outcomes.T]
    return np.vstack([weight @ outcomes / weight.sum(), np.transpose(quantiles)])


def _difference(row: Floats, past: NDArray[np.int64], day: NDArray[np.int64]) -> Floats:
    """Return how much an input differs between each past day and the day ahead, over the day and the day before it."""
    profile = np.sqrt(mean_of_known(((row[past] - row[day]) ** 2).T))
    level = rolling_mean(row, HOURS_PER_DAY)
    lead_in = np.abs(level[np.maximum(past[:, 0] - 1, 0)] - level[day[0] - 1])
    return PROFILE_WEIGHT * np.nan_to_num(profile, nan=UNKNOWN_DIFFERENCE) + LEAD_IN_WEIGHT * np.nan_to_num(
        lead_in, nan=UNKNOWN_DIFFERENCE
    )


def _standardize(problem: Problem) -> Floats:
    """Return each input in standard deviations from its average, leaving out inputs that don't vary."""
    rows: list[Floats] = []
    for row in problem.inputs:
        known = row[: problem.origin][np.isfinite(row[: problem.origin])]
        if len(known) and known.std() > 0:
            rows.append((row - known.mean()) / known.std())
    return np.array(rows)
