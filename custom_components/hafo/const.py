"""Constants for the Home Assistant Forecaster integration."""

from typing import Final

DOMAIN: Final = "hafo"

# Configuration keys
CONF_FORECAST_TYPE: Final = "forecast_type"
CONF_INPUTS: Final = "inputs"
CONF_OUTPUTS: Final = "outputs"
CONF_HISTORY_DAYS: Final = "history_days"
CONF_FORECAST_DAYS: Final = "forecast_days"
CONF_CONTEXT_DAYS: Final = "context_days"
CONF_ADVANCED: Final = "advanced"
CONF_LOWEST: Final = "lowest"
CONF_HIGHEST: Final = "highest"

# What a limit can be other than a number
LIMIT_AUTO: Final = "auto"
LIMIT_NONE: Final = "none"
LIMIT_NUMBER: Final = "number"

# Default values
DEFAULT_HISTORY_DAYS: Final = 7
DEFAULT_FORECAST_DAYS: Final = 3
DEFAULT_CONTEXT_DAYS: Final = 56

# The entities that have the hourly statistics forecasts are made from
EQUATION_DOMAINS: Final = ("sensor",)
# The entities that can have a history or a forecast
INPUT_DOMAINS: Final = ("sensor", "weather")

# Attribute keys
ATTR_FORECAST: Final = "forecast"
ATTR_LAST_UPDATED: Final = "last_forecast_update"
ATTR_OUTPUT: Final = "output"
ATTR_INTERPOLATION_MODE: Final = "interpolation_mode"

# Each forecast value is the average over the hour it starts, so it holds until the next point
INTERPOLATION_MODE_PREVIOUS: Final = "previous"
