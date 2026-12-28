"""What every forecaster works from and provides."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field, replace
from functools import cached_property
from pathlib import Path
from typing import ClassVar, Final, Literal, Self

import numpy as np
from numpy.typing import NDArray

from custom_components.hafo.calendar import HOURS_PER_DAY, Calendar, Floats
from custom_components.hafo.const import CONF_ADVANCED, CONF_FORECAST_DAYS, CONF_INPUTS, CONF_OUTPUTS
from custom_components.hafo.settings import Settings

from .limits import Limits

# The low end, middle and high end of the likely range, by the share of outcomes expected to be lower
QUANTILES: Final = {"p10": 0.1, "p50": 0.5, "p90": 0.9}


@dataclass(frozen=True)
class Problem:
    """One forecast to make.

    Attributes:
        calendar: Local time of the past hours and then the hours to forecast.
        output: What the output was in each past hour, NaN where unknown.
        inputs: A row for each input over the past and then the hours to forecast, NaN where unknown.

    """

    calendar: Calendar
    output: Floats
    inputs: Floats

    @property
    def origin(self) -> int:
        """Return the index of the first hour to forecast."""
        return len(self.output)

    @cached_property
    def known(self) -> NDArray[np.int64]:
        """Return the indices of the past hours the output is known in."""
        return np.flatnonzero(np.isfinite(self.output))


@dataclass(frozen=True)
class Forecast:
    """What to expect of an output.

    Attributes:
        values: The average to expect in each hour, NaN where there is no forecast.
        quantiles: A row for each of ``QUANTILES``, NaN where there is no telling.

    """

    values: Floats
    quantiles: Floats


@dataclass(frozen=True)
class Download:
    """A file that a forecaster needs, which is downloaded once and checked."""

    name: str
    url: str
    sha256: str


@dataclass(frozen=True)
class Forecaster(ABC):
    """A way of forecasting an output.

    A subclass describes itself to the rest of hafo with its class attributes.

    Attributes:
        forecast_type: Its name in the settings, and in the translations of the setup form.
        days_setting: The setting that ``days`` is.
        advanced_settings: The advanced settings that only this forecaster has.
        uses_inputs: Whether it learns from inputs.
        lookback_days: How many past days are used.
        min_days: How many days of readings an output needs.
        download: The file it needs, if any.
        spike_reach: How many times as far from the median as ordinary readings a reading can go, before it is taken
            for a spike that would do more harm than good.
        days: How many days are forecast.
        limits: The lowest and highest the output can be.

    """

    forecast_type: ClassVar[str]
    days_setting: ClassVar[Literal["forecast_days", "history_days"]] = CONF_FORECAST_DAYS
    advanced_settings: ClassVar[tuple[str, ...]] = ()
    uses_inputs: ClassVar[bool] = False
    lookback_days: ClassVar[int]
    min_days: ClassVar[int] = 0
    download: ClassVar[Download | None] = None
    spike_reach: ClassVar[float] = 2

    days: int
    limits: Limits = field(default=Limits(), kw_only=True)

    @classmethod
    def setting_names(cls) -> tuple[str, ...]:
        """Return the settings the setup form asks for, in the order it shows them."""
        inputs = (CONF_INPUTS,) if cls.uses_inputs else ()
        return CONF_OUTPUTS, *inputs, cls.days_setting, CONF_ADVANCED

    @classmethod
    def from_settings(cls, settings: Settings, downloads: Path) -> Self:  # noqa: ARG003
        """Return the forecaster with a forecast's settings, and the folder its download is in."""
        return cls(settings[cls.days_setting], limits=Limits.from_settings(settings))

    @property
    def history_hours(self) -> int:
        """Return how many past hours are used."""
        return self.lookback_days * HOURS_PER_DAY

    @property
    def recent_days(self) -> int:
        """Return how many of the latest days the ``min_days`` of readings have to be from."""
        return self.lookback_days

    @property
    def horizon(self) -> int:
        """Return how many hours are forecast."""
        return self.days * HOURS_PER_DAY

    def forecast(self, problem: Problem) -> Forecast:
        """Forecast the hours after the problem's history, within the limits."""
        output = self.limits.clip_readings(problem.output, self.spike_reach)
        found = self._forecast(replace(problem, output=output))
        return Forecast(self.limits.clip_forecast(found.values), self.limits.clip_forecast(found.quantiles))

    @abstractmethod
    def _forecast(self, problem: Problem) -> Forecast:
        """Forecast the hours after the problem's history, whose readings are within the limits."""
