"""Find readings that only repeat a value the recorder was stuck on."""

import numpy as np

from .calendar import HOURS_PER_DAY, Floats

# A sensor's normal stillness is the longest it stood still, leaving out this many longer times that may be faults
LONGER_TIMES = 8
# Days of readings to judge what is normal from. In a shorter time, an air conditioner that is off for a few mild days
# would look the same as a fault.
MIN_DAYS = 120
# Times to have seen it stand still or move before judging what is normal
MIN_RUNS = 30
# Being still for this many times longer than normal, and for at least a day, means the readings are stuck
STUCK_RATIO = 3


def without_stuck_readings(values: Floats) -> Floats:
    """Return a series with the readings it was stuck on replaced by NaN.

    When a sensor or Home Assistant itself stops updating, statistics go on
    repeating the last value, day and night. Learning from that would teach an
    engine that solar panels work in the dark. A sensor that is often still,
    such as a rain gauge, is judged by how still it usually is.
    """
    known = np.flatnonzero(np.isfinite(values))
    if len(known) < MIN_DAYS * HOURS_PER_DAY:
        return values
    readings = values[known]
    moved = ~np.isclose(readings[1:], readings[:-1], rtol=1e-9, atol=0.0) | (np.diff(known) > 1)
    edges = np.flatnonzero(np.concatenate([[True], moved, [True]]))
    lengths = np.diff(edges)
    if len(lengths) < MIN_RUNS:
        return values
    normal = np.sort(lengths)[-1 - LONGER_TIMES]
    stuck = (lengths >= HOURS_PER_DAY) & (lengths > STUCK_RATIO * normal)
    cleaned = values.copy()
    cleaned[known[np.repeat(stuck, lengths)]] = np.nan
    return cleaned
