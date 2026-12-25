"""The ways of forecasting, each working on hourly values."""

from .base import Forecaster, Problem
from .historical_shift import HistoricalShift

__all__ = ["Forecaster", "HistoricalShift", "Problem"]
