"""What every forecaster works from and provides."""

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any, ClassVar, Final, Self

import numpy as np
from numpy.typing import NDArray

from custom_components.hafo.calendar import HOURS_PER_DAY, Calendar, Floats
from custom_components.hafo.const import CONF_ADVANCED, CONF_FORECAST_DAYS, CONF_INPUTS, CONF_OUTPUTS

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
        days: How many days are forecast.

    """

    forecast_type: ClassVar[str]
    days_setting: ClassVar[str] = CONF_FORECAST_DAYS
    advanced_settings: ClassVar[tuple[str, ...]] = ()
    uses_inputs: ClassVar[bool] = False
    lookback_days: ClassVar[int]
    min_days: ClassVar[int] = 0
    download: ClassVar[Download | None] = None

    days: int

    @classmethod
    def setting_names(cls) -> tuple[str, ...]:
        """Return the settings the setup form asks for, in the order it shows them."""
        inputs = (CONF_INPUTS,) if cls.uses_inputs else ()
        return *inputs, CONF_OUTPUTS, cls.days_setting, CONF_ADVANCED

    @classmethod
    def from_settings(cls, settings: Mapping[str, Any], downloads: Path) -> Self:  # noqa: ARG003
        """Return the forecaster with a forecast's settings, and the folder its download is in."""
        return cls(settings[cls.days_setting])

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

    @abstractmethod
    def forecast(self, problem: Problem) -> Forecast:
        """Forecast the hours after the problem's history."""
