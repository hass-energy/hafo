"""Forecast with a network that has already learned from many other series."""

from dataclasses import dataclass
from pathlib import Path
from typing import Self

import numpy as np

from custom_components.hafo.calendar import HOURS_PER_DAY
from custom_components.hafo.const import CONF_ADVANCED, CONF_CONTEXT_DAYS
from custom_components.hafo.settings import Settings

from .base import QUANTILES, Download, Forecast, Forecaster, Problem
from .limits import Limits
from .network import LEVELS, MAX_HORIZON, Weights, forecast_quantiles

MODEL = Download(
    name="chronos-3-mini-dc42c2b3.safetensors",
    url="https://huggingface.co/amazon/chronos-3-mini/resolve/beab35ff4ac40b6a0c1c814cc2911c87af64cc2f/model.safetensors",
    sha256="dc42c2b3f18cfac3838af76fc325a54a88ddf44b170268a80f719b133504ca4c",
)

# The network does better on an hourly series when each hour is shown to it as four steps
STEPS_PER_HOUR = 4

_EDGES = np.concatenate([[0.0], LEVELS, [1.0]])
# The share of outcomes nearest to each level, which averages the levels into an expected value
_SHARES = (_EDGES[2:] - _EDGES[:-2]) / (_EDGES[2:] - _EDGES[:-2]).sum()
# Which of the levels are those of the likely range
_RANGE = np.searchsorted(LEVELS, tuple(QUANTILES.values()))


@dataclass(frozen=True)
class Chronos3(Forecaster):
    """Forecast with Chronos-3, whose weights are in a file."""

    forecast_type = "chronos_3"
    uses_inputs = True
    advanced_settings = (CONF_CONTEXT_DAYS,)
    # A forecast stays in the range the output was in over this long
    lookback_days = 365
    min_days = 3
    download = MODEL
    # The network can learn a rare event, such as one of every four weeks, which would be cut down if this was lower
    spike_reach = 10

    context_days: int
    path: Path

    @classmethod
    def from_settings(cls, settings: Settings, downloads: Path) -> Self:
        """Return the forecaster with a forecast's settings, and the folder its download is in."""
        return cls(
            settings[cls.days_setting],
            settings[CONF_ADVANCED][CONF_CONTEXT_DAYS],
            downloads / MODEL.name,
            limits=Limits.from_settings(settings),
        )

    @property
    def recent_days(self) -> int:
        """Return how many days the network is shown, which is where it needs readings."""
        return self.context_days

    def _forecast(self, problem: Problem) -> Forecast:
        """Forecast the hours after the problem's history, within the range the output has been seen in."""
        steps = min(STEPS_PER_HOUR, MAX_HORIZON // self.horizon)
        output = np.concatenate([problem.output, np.full(self.horizon, np.nan)])
        series = np.repeat(np.vstack([output, problem.inputs]), steps, axis=1)
        first = max(problem.origin - self.context_days * HOURS_PER_DAY, 0)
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
