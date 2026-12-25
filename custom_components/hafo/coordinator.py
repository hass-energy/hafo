"""Keep a forecast up to date."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers.event import async_track_utc_time_change
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
import numpy as np

from . import const
from .calendar import Calendar, epoch_hour, hour_time
from .const import CONF_FORECAST_DAYS, CONF_FORECAST_TYPE, CONF_HISTORY_DAYS, CONF_OUTPUTS, DOMAIN
from .errors import ForecastError, Reason
from .forecasters import QUANTILES, Forecaster, HistoricalShift, Problem, TypicalWeek
from .history import async_get_history

_LOGGER = logging.getLogger(__name__)

# The recorder adds up an hour's statistics seconds after it ends, and nothing changes until the next hour.
# Its hours are those of UTC, which start at half past in some time zones.
UPDATE_MINUTE = 1

type HafoConfigEntry = ConfigEntry[ForecastCoordinator]


@dataclass(frozen=True, slots=True)
class ForecastPoint:
    """What to expect in one hour, and each of the forecasters' ``QUANTILES`` that is known."""

    time: datetime
    value: float
    quantiles: Mapping[str, float]


@dataclass(frozen=True, slots=True)
class ForecastResult:
    """The forecast of one output."""

    forecast: list[ForecastPoint]
    unit: str | None
    generated_at: datetime


def create_forecaster(settings: Mapping[str, Any]) -> Forecaster:
    """Return the forecaster a forecast's settings ask for."""
    match settings[CONF_FORECAST_TYPE]:
        case const.FORECAST_TYPE_HISTORICAL_SHIFT:
            return HistoricalShift(settings[CONF_HISTORY_DAYS])
        case const.FORECAST_TYPE_TYPICAL_WEEK:
            return TypicalWeek(settings[CONF_FORECAST_DAYS])
        case unknown:
            msg = f"Unknown forecast type: {unknown}"
            raise ValueError(msg)


class ForecastCoordinator(DataUpdateCoordinator[dict[str, ForecastResult]]):
    """Forecasts every output once an hour. An output that can't be forecast is left out."""

    config_entry: HafoConfigEntry

    def __init__(self, hass: HomeAssistant, entry: HafoConfigEntry) -> None:
        """Initialize from a config entry, where its options replace what it was created with."""
        super().__init__(hass, _LOGGER, config_entry=entry, name=f"{DOMAIN}_{entry.title}")
        self.settings: Mapping[str, Any] = {**entry.data, **entry.options}
        self.outputs: list[str] = self.settings[CONF_OUTPUTS]
        self._forecaster = create_forecaster(self.settings)

    async def async_start(self) -> None:
        """Make the first forecast, then a new one each hour until the entry unloads."""
        await self.async_config_entry_first_refresh()
        self.config_entry.async_on_unload(
            async_track_utc_time_change(self.hass, self._async_update_again, minute=UPDATE_MINUTE, second=0)
        )
        if self.hass.state is not CoreState.running:
            # The integrations that provide the entities may not have loaded yet
            self.config_entry.async_on_unload(async_at_started(self.hass, self._async_update_again))

    async def _async_update_again(self, _event: object) -> None:
        await self.async_refresh()

    async def _async_update_data(self) -> dict[str, ForecastResult]:
        """Forecast each output from its history."""
        now = dt_util.now()
        hours = self._forecaster.history_hours
        start = epoch_hour(now) - hours
        history = await async_get_history(self.hass, self.outputs, start, hours)
        calendar = Calendar.build(start, hours + self._forecaster.horizon)

        results: dict[str, ForecastResult] = {}
        errors: list[ForecastError] = []
        for output, series in history.items():
            if isinstance(series, ForecastError):
                errors.append(series)
                continue
            problem = Problem(calendar, series.values)
            forecast = await self.hass.async_add_executor_job(self._forecaster.forecast, problem)
            points = [
                ForecastPoint(
                    hour_time(epoch_hour(now) + int(hour)),
                    float(forecast.values[hour]),
                    {
                        key: float(value)
                        for key, value in zip(QUANTILES, forecast.quantiles[:, hour], strict=True)
                        if np.isfinite(value)
                    },
                )
                for hour in np.flatnonzero(np.isfinite(forecast.values))
            ]
            if points:
                results[output] = ForecastResult(points, series.unit, now)
            else:
                errors.append(ForecastError(Reason.NO_HISTORY, entity=output))
        if not results:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key=errors[0].translation_key,
                translation_placeholders=errors[0].translation_placeholders,
            ) from errors[0]
        for error in errors:
            _LOGGER.warning("%s leaves out an output: %s", self.name, error)
        return results
