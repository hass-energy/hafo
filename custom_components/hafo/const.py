"""Constants for the Home Assistant Forecaster integration."""

from typing import Final

DOMAIN: Final = "hafo"

# Configuration keys
CONF_FORECAST_TYPE: Final = "forecast_type"
CONF_INPUTS: Final = "inputs"
CONF_OUTPUTS: Final = "outputs"
CONF_HISTORY_DAYS: Final = "history_days"
CONF_FORECAST_DAYS: Final = "forecast_days"

# Forecast types
FORECAST_TYPE_HISTORICAL_SHIFT: Final = "historical_shift"
FORECAST_TYPE_TYPICAL_WEEK: Final = "typical_week"
FORECAST_TYPE_REGRESSION: Final = "regression"
FORECAST_TYPE_CHRONOS_3: Final = "chronos_3"
FORECAST_TYPE_SIMILAR_DAYS: Final = "similar_days"
FORECAST_TYPE_BOOSTED_TREES: Final = "boosted_trees"

# Default values
DEFAULT_HISTORY_DAYS: Final = 7
DEFAULT_FORECAST_DAYS: Final = 3

# The entities that have the hourly statistics forecasts are made from
EQUATION_DOMAINS: Final = ("sensor",)

# Attribute keys
ATTR_FORECAST: Final = "forecast"
ATTR_LAST_UPDATED: Final = "last_forecast_update"
ATTR_OUTPUT: Final = "output"
ATTR_INTERPOLATION_MODE: Final = "interpolation_mode"

# Each forecast value is the average over the hour it starts, so it holds until the next point
INTERPOLATION_MODE_PREVIOUS: Final = "previous"
