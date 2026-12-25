"""Keep readings and forecasts within what makes sense."""

from collections.abc import Mapping
from dataclasses import dataclass
import math
from typing import Any, Self

import numpy as np

from custom_components.hafo.calendar import Floats
from custom_components.hafo.const import CONF_ADVANCED, CONF_HIGHEST, CONF_LOWEST, LIMIT_AUTO, LIMIT_NONE

# Readings are ordinary up to where only this percentage of them is more extreme
RARE_PERCENT = 1.0


@dataclass(frozen=True)
class Limits:
    """The lowest and highest an output can be.

    One that is None is worked out from the readings, and an infinite one is no limit.
    """

    lowest: float | None = None
    highest: float | None = None

    @classmethod
    def from_settings(cls, settings: Mapping[str, Any]) -> Self:
        """Return the limits in a forecast's settings. Raises ValueError for one that isn't a number."""
        advanced = settings[CONF_ADVANCED]
        return cls(_limit(advanced[CONF_LOWEST], -math.inf), _limit(advanced[CONF_HIGHEST], math.inf))

    def clip_readings(self, output: Floats, reach: float) -> Floats:
        """Return the readings to learn from.

        A price can jump to a hundred times its usual level for one hour. That
        hour would count more than months of others in an average or a least
        squares fit, and distort forecasts for weeks. Where there is no limit to
        go by, readings can go up to ``reach`` times as far from the median as
        the ordinary ones do.
        """
        readings = output[np.isfinite(output)]
        if not len(readings):
            return output
        low, middle, high = np.percentile(readings, [RARE_PERCENT, 50, 100 - RARE_PERCENT])
        lowest, highest = self.lowest, self.highest
        # Where nearly all readings are the same, the others are what there is to learn about
        if lowest is None:
            lowest = middle - reach * (middle - low) if low < middle else -math.inf
        if highest is None:
            highest = middle + reach * (high - middle) if high > middle else math.inf
        return np.clip(output, lowest, highest)

    def clip_forecast(self, values: Floats) -> Floats:
        """Return a forecast within the limits that were set."""
        return np.clip(
            values,
            -math.inf if self.lowest is None else self.lowest,
            math.inf if self.highest is None else self.highest,
        )


def _limit(setting: str, unlimited: float) -> float | None:
    """Return a limit from its setting."""
    if setting == LIMIT_AUTO:
        return None
    if setting == LIMIT_NONE:
        return unlimited
    if not math.isfinite(value := float(setting)):
        raise ValueError(setting)
    return value
