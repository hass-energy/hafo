"""Add up the effects of the time of day, recent use and each input."""

from dataclasses import dataclass, replace

import numpy as np

from custom_components.hafo.calendar import HOURS_PER_DAY, Floats

from .base import Forecast, Problem
from .features import continue_from_latest, recency, rolling_mean, usual_at_hour, usual_level
from .quantiles import quantiles_from_errors
from .spikes import without_spikes

LOOKBACK_DAYS = 365
HALF_LIFE_DAYS = 60.0
# Keeps effects small that the history says little about
PENALTY = 10.0
# An input's curve bends at these quantiles of the values it has been seen at
BENDS = (0.1, 0.3, 0.5, 0.7, 0.9)
# Hours an input has to be known in before its effect is learned
MIN_INPUT_HOURS = 72


@dataclass(frozen=True)
class Regression:
    """A penalized linear fit, counting recent hours most."""

    days: int
    min_days: int = 14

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
        # Everything is brought to a scale of about one, for the penalty to mean the same in any unit
        mean, spread = output.mean(), output.std() or 1.0
        features = np.column_stack(
            [
                np.ones(len(problem.calendar)),
                *_time_features(problem),
                (usual_at_hour(problem) - mean) / spread,
                (usual_level(problem) - mean) / spread,
                *(column for row in problem.inputs for column in _input_features(row, problem)),
            ]
        )
        weighted = features[known] * recency(problem, known, HALF_LIFE_DAYS)[:, None]
        penalty = np.full(features.shape[1], PENALTY)
        penalty[0] = 1e-6
        effects = np.linalg.solve(
            weighted.T @ features[known] + np.diag(penalty), weighted.T @ ((output - mean) / spread)
        )
        fitted = features @ effects * spread + mean
        values = continue_from_latest(fitted, problem)
        return Forecast(values, quantiles_from_errors(values, fitted[: problem.origin], problem))


def _time_features(problem: Problem) -> Floats:
    """Return a column for each hour of the day, and another for it at weekends, as rows."""
    at_hour = np.eye(HOURS_PER_DAY)[problem.calendar.hour].T
    return np.concatenate([at_hour, at_hour * problem.calendar.weekend])


def _input_features(row: Floats, problem: Problem) -> list[Floats]:
    """Return an input's curve, as it is and averaged over a day, each of which can differ by time of day."""
    angle = 2 * np.pi * problem.calendar.hour / HOURS_PER_DAY
    columns: list[Floats] = []
    for values in (row, rolling_mean(row, HOURS_PER_DAY)):
        seen = values[problem.known]
        seen = seen[np.isfinite(seen)]
        if len(seen) < MIN_INPUT_HOURS or seen.std() <= 1e-9 * max(abs(seen.mean()), 1.0):
            continue
        low, high = seen.min(), seen.max()
        # A bend at either end of the range adds nothing
        bends = {float(bend) for bend in np.quantile(seen, BENDS) if low < bend < high}
        finite = np.isfinite(values)
        limited = np.clip(np.where(finite, values, seen.mean()), low, high)
        curve = [limited - seen.mean(), *(np.maximum(limited - bend, 0.0) * finite for bend in sorted(bends))]
        columns += [
            finite.astype(np.float64),
            *(part / seen.std() * shape for part in curve for shape in (1.0, np.sin(angle), np.cos(angle))),
        ]
    return columns
