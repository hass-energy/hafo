"""The ways of forecasting, each working on hourly values."""

from .base import QUANTILES, Forecast, Forecaster, Problem
from .boosted_trees import BoostedTrees
from .chronos import Chronos3
from .features import input_row
from .historical_shift import HistoricalShift
from .regression import Regression
from .similar_days import SimilarDays
from .typical_week import TypicalWeek

__all__ = [
    "QUANTILES",
    "BoostedTrees",
    "Chronos3",
    "Forecast",
    "Forecaster",
    "HistoricalShift",
    "Problem",
    "Regression",
    "SimilarDays",
    "TypicalWeek",
    "input_row",
]
