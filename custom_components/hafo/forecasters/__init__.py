"""The ways of forecasting, each working on hourly values."""

from .base import QUANTILES, Forecast, Forecaster, Problem
from .features import input_row
from .historical_shift import HistoricalShift
from .regression import Regression
from .typical_week import TypicalWeek

__all__ = [
    "QUANTILES",
    "Forecast",
    "Forecaster",
    "HistoricalShift",
    "Problem",
    "Regression",
    "TypicalWeek",
    "input_row",
]
