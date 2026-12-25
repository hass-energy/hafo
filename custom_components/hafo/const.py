"""Constants for the Home Assistant Forecaster integration."""

from typing import Final

DOMAIN: Final = "hafo"

# Configuration keys
CONF_FORECAST_TYPE: Final = "forecast_type"
CONF_OUTPUTS: Final = "outputs"
CONF_HISTORY_DAYS: Final = "history_days"

# Forecast types
FORECAST_TYPE_HISTORICAL_SHIFT: Final = "historical_shift"

# Default values
DEFAULT_HISTORY_DAYS: Final = 7

# The entities that have the hourly statistics forecasts are made from
EQUATION_DOMAINS: Final = ("sensor",)

# Attribute keys
ATTR_FORECAST: Final = "forecast"
ATTR_LAST_UPDATED: Final = "last_forecast_update"
ATTR_OUTPUT: Final = "output"
ATTR_HISTORY_DAYS: Final = "history_days"
ATTR_INTERPOLATION_MODE: Final = "interpolation_mode"

# Each forecast value is the average over the hour it starts, so it holds until the next point
INTERPOLATION_MODE_PREVIOUS: Final = "previous"
