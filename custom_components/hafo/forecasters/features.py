"""What the forecasters that learn from inputs have in common."""

import numpy as np
from numpy.typing import NDArray

from custom_components.hafo.calendar import HOURS_PER_DAY, Calendar, Floats

from .base import Problem

# Days averaged to repeat an input's daily pattern, and an output's
INPUT_PATTERN_DAYS = 3
OUTPUT_PATTERN_DAYS = 7
# A pattern is read from days at least this far back, which a forecast of the second day ahead has to do
PATTERN_LAG_DAYS = 2


def input_row(history: Floats, future: Floats, calendar: Calendar) -> Floats:
    """Return what a forecast can know of an input in each past hour and each hour to forecast.

    Hours without a forecast follow the input's daily pattern. When all of them
    do, the pattern takes the place of the past as well. A forecaster then
    learns how much the pattern says about the output, and not how much the
    real value would have said.
    """
    pattern = recent_pattern(history, calendar, INPUT_PATTERN_DAYS)
    if not np.isfinite(future).any():
        return pattern
    return np.concatenate([history, np.where(np.isfinite(future), future, pattern[len(history) :])])


def recent_pattern(history: Floats, calendar: Calendar, days: int) -> Floats:
    """Return the average at each hour's time of day over the latest days a forecast of it could have used.

    Covers every hour of the calendar, which runs past the history, and is NaN
    where those days have no reading.
    """
    hours = np.arange(len(calendar))
    ahead = np.maximum(hours - len(history), 0)
    first = np.maximum(ahead // HOURS_PER_DAY + 1, PATTERN_LAG_DAYS)
    source = calendar.days_before(hours, first + np.arange(days)[:, None])
    usable = (source >= 0) & (source < len(history))
    return mean_of_known(np.where(usable, history[np.where(usable, source, 0)], np.nan))


def usual_at_hour(problem: Problem) -> Floats:
    """Return the output's average at each hour's time of day over the latest week a forecast could have used."""
    pattern = recent_pattern(problem.output, problem.calendar, OUTPUT_PATTERN_DAYS)
    return np.where(np.isfinite(pattern), pattern, problem.output[problem.known].mean())


def usual_level(problem: Problem) -> Floats:
    """Return the output's average over the latest week a forecast of each hour could have used."""
    level = rolling_mean(problem.output, OUTPUT_PATTERN_DAYS * HOURS_PER_DAY)
    latest = np.arange(len(problem.calendar)) - PATTERN_LAG_DAYS * HOURS_PER_DAY - 1
    latest[problem.origin :] = problem.origin - 1
    values = np.where(latest >= 0, level[np.maximum(latest, 0)], np.nan)
    return np.where(np.isfinite(values), values, problem.output[problem.known].mean())


def rolling_mean(row: Floats, hours: int) -> Floats:
    """Return the average over each hour and the ones before it, NaN where none of them is known."""
    finite = np.isfinite(row)
    total = np.concatenate([[0.0], np.cumsum(np.where(finite, row, 0.0))])
    count = np.concatenate([[0], np.cumsum(finite)])
    end = np.arange(1, len(row) + 1)
    begin = np.maximum(end - hours, 0)
    known = count[end] - count[begin]
    return np.divide(total[end] - total[begin], known, out=np.full(len(row), np.nan), where=known > 0)


def recency(problem: Problem, hours: NDArray[np.int64], half_life_days: float) -> Floats:
    """Return a weight for each past hour that halves with every ``half_life_days`` of age."""
    return np.exp2((hours - problem.origin) / (HOURS_PER_DAY * half_life_days))


def continue_from_latest(fitted: Floats, problem: Problem) -> Floats:
    """Return the hours to forecast of a fit to every hour, starting from how far off the latest one was.

    An error fades as fast as errors did in the past, and the result stays in
    the range the output has been seen in.
    """
    past, ahead = fitted[: problem.origin], fitted[problem.origin :]
    errors = problem.output - past
    both = np.isfinite(errors[:-1]) & np.isfinite(errors[1:])
    before, after = errors[:-1][both], errors[1:][both]
    scale = before @ before
    share = np.clip(before @ after / scale, 0.0, 0.98) if scale > 0 else 0.0
    latest = np.nan_to_num(errors[-1])
    seen = problem.output[problem.known]
    return np.clip(ahead + latest * share ** np.arange(1, len(ahead) + 1), seen.min(), seen.max())


def mean_of_known(values: Floats) -> Floats:
    """Return the mean of each column's known values, NaN where there are none."""
    finite = np.isfinite(values)
    count = finite.sum(axis=0)
    total = np.where(finite, values, 0.0).sum(axis=0)
    return np.divide(total, count, out=np.full(len(count), np.nan), where=count > 0)
