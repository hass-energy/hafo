"""Keep rare spikes from misleading a forecaster."""

import numpy as np

from custom_components.hafo.calendar import Floats

# Readings are ordinary up to where only this percentage of them is more extreme
RARE_PERCENT = 1.0


def without_spikes(
    output: Floats, reach: float = 2, *, lowest: float | None = None, highest: float | None = None
) -> Floats:
    """Return an output with its rare spikes cut down.

    A price can jump to a hundred times its usual level for one hour. That hour
    would count more than months of others in an average or a least squares fit,
    and distort forecasts for weeks. Readings can go up to ``reach`` times as
    far from the median as the ordinary ones do, or to the ``lowest`` and
    ``highest`` that are known to be real.
    """
    readings = output[np.isfinite(output)]
    if not len(readings):
        return output
    low, middle, high = np.percentile(readings, [RARE_PERCENT, 50, 100 - RARE_PERCENT])
    # Where nearly all readings are the same, the others are what there is to learn about
    if lowest is None:
        lowest = middle - reach * (middle - low) if low < middle else -np.inf
    if highest is None:
        highest = middle + reach * (high - middle) if high > middle else np.inf
    return np.clip(output, lowest, highest)
