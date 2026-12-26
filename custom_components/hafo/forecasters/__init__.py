"""The ways of forecasting, each working on hourly values.

Every forecaster is a module of its own in this package. It is found by being
there, and its class says all that the rest of hafo needs to know about it.
"""

from collections.abc import Iterator, Mapping
from importlib import import_module
from pkgutil import iter_modules
from typing import Final

from custom_components.hafo.const import CONF_FORECAST_TYPE

from .base import QUANTILES, Download, Forecast, Forecaster, Problem

__all__ = ["FORECASTERS", "QUANTILES", "Download", "Forecast", "Forecaster", "Problem", "settings_in_use"]


def _discover() -> Iterator[type[Forecaster]]:
    """Return the forecasters that this package's modules define."""
    for module in iter_modules(__path__, f"{__name__}."):
        for found in vars(import_module(module.name)).values():
            if isinstance(found, type) and issubclass(found, Forecaster) and found.__module__ == module.name:
                yield found


FORECASTERS: Final[Mapping[str, type[Forecaster]]] = {
    found.forecast_type: found for found in _discover() if found is not Forecaster
}
"""Every forecaster, by its ``forecast_type``."""


def settings_in_use[T](stored: Mapping[str, T]) -> dict[str, T]:
    """Return a forecast's settings, without those it only keeps in case another forecaster needs them again."""
    forecaster = FORECASTERS.get(str(stored[CONF_FORECAST_TYPE]))
    names = {CONF_FORECAST_TYPE, *forecaster.setting_names()} if forecaster else stored.keys()
    return {name: value for name, value in stored.items() if name in names}
