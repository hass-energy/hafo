"""Keep a forecast up to date."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
import numpy as np

from . import const
from .calendar import HOURS_PER_DAY, Calendar, epoch_hour, hour_time
from .const import CONF_FORECAST_DAYS, CONF_FORECAST_TYPE, CONF_HISTORY_DAYS, CONF_INPUTS, CONF_OUTPUTS, DOMAIN
from .errors import ForecastError, Reason
from .forecasters import (
    QUANTILES,
    BoostedTrees,
    Chronos3,
    Forecaster,
    HistoricalShift,
    Problem,
    Regression,
    SimilarDays,
    TypicalWeek,
    input_row,
)
from .history import Series, async_get_history
from .model import async_ensure_model, model_path
from .published import published_forecast

_LOGGER = logging.getLogger(__name__)

# The recorder adds up an hour's statistics seconds after it ends, and nothing changes until the next hour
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


def create_forecaster(hass: HomeAssistant, settings: Mapping[str, Any]) -> Forecaster:
    """Return the forecaster a forecast's settings ask for."""
    match settings[CONF_FORECAST_TYPE]:
        case const.FORECAST_TYPE_HISTORICAL_SHIFT:
            return HistoricalShift(settings[CONF_HISTORY_DAYS])
        case const.FORECAST_TYPE_TYPICAL_WEEK:
            return TypicalWeek(settings[CONF_FORECAST_DAYS])
        case const.FORECAST_TYPE_REGRESSION:
            return Regression(settings[CONF_FORECAST_DAYS])
        case const.FORECAST_TYPE_CHRONOS_3:
            return Chronos3(settings[CONF_FORECAST_DAYS], model_path(hass))
        case const.FORECAST_TYPE_BOOSTED_TREES:
            return BoostedTrees(settings[CONF_FORECAST_DAYS])
        case const.FORECAST_TYPE_SIMILAR_DAYS:
            return SimilarDays(settings[CONF_FORECAST_DAYS])
        case unknown:
            msg = f"Unknown forecast type: {unknown}"
            raise ValueError(msg)


async def async_get_problems(
    hass: HomeAssistant, settings: Mapping[str, Any], now: datetime
) -> tuple[dict[str, tuple[Problem, str | None]], dict[str, ForecastError]]:
    """Return the forecast to make of each output with its unit, and why the other outputs and inputs can't be used."""
    forecaster = create_forecaster(hass, settings)
    hours, current = forecaster.history_hours, epoch_hour(now)
    outputs, inputs = settings[CONF_OUTPUTS], settings.get(CONF_INPUTS, [])
    history = await async_get_history(hass, [*outputs, *inputs], current - hours, hours)
    calendar = Calendar.build(current - hours, hours + forecaster.horizon)
    errors = {equation: found for equation, found in history.items() if isinstance(found, ForecastError)}
    rows = [
        input_row(found.values, published_forecast(hass, equation, current, forecaster.horizon), calendar)
        for equation in inputs
        if isinstance(found := history[equation], Series)
    ]
    problems: dict[str, tuple[Problem, str | None]] = {}
    for output in outputs:
        if not isinstance(found := history[output], Series):
            continue
        problem = Problem(calendar, found.values, np.array(rows).reshape(len(rows), len(calendar)))
        if len(problem.known) < forecaster.min_days * HOURS_PER_DAY:
            errors[output] = ForecastError(
                Reason.TOO_LITTLE_HISTORY,
                entity=output,
                known=str(len(problem.known) // HOURS_PER_DAY),
                needed=str(forecaster.min_days),
            )
        else:
            problems[output] = problem, found.unit
    return problems, errors


class ForecastCoordinator(DataUpdateCoordinator[dict[str, ForecastResult]]):
    """Forecasts every output once an hour. An output that can't be forecast is left out."""

    config_entry: HafoConfigEntry

    def __init__(self, hass: HomeAssistant, entry: HafoConfigEntry) -> None:
        """Initialize from a config entry, where its options replace what it was created with."""
        super().__init__(hass, _LOGGER, config_entry=entry, name=f"{DOMAIN}_{entry.title}")
        self.settings: Mapping[str, Any] = {**entry.data, **entry.options}
        self.outputs: list[str] = self.settings[CONF_OUTPUTS]
        self._forecaster = create_forecaster(hass, self.settings)

    async def async_start(self) -> None:
        """Make the first forecast, then a new one each hour until the entry unloads."""
        await self.async_config_entry_first_refresh()
        self.config_entry.async_on_unload(
            async_track_time_change(self.hass, self._async_hourly_update, minute=UPDATE_MINUTE, second=0)
        )

    async def _async_hourly_update(self, _now: datetime) -> None:
        await self.async_refresh()

    async def _async_update_data(self) -> dict[str, ForecastResult]:
        """Forecast each output from its history."""
        if self.settings[CONF_FORECAST_TYPE] == const.FORECAST_TYPE_CHRONOS_3:
            try:
                await async_ensure_model(self.hass)
            except ForecastError as error:
                raise _update_failed(error) from error
        now = dt_util.now()
        problems, errors = await async_get_problems(self.hass, self.settings, now)
        results: dict[str, ForecastResult] = {}
        for output, (problem, unit) in problems.items():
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
                results[output] = ForecastResult(points, unit, now)
            else:
                errors[output] = ForecastError(Reason.NO_HISTORY, entity=output)
        if not results:
            error = errors[self.outputs[0]]
            raise _update_failed(error) from error
        for equation, error in errors.items():
            _LOGGER.warning("%s leaves out %s: %s", self.name, equation, error)
        return results


def _update_failed(error: ForecastError) -> UpdateFailed:
    """Return a failure to update for the same reason as an error."""
    return UpdateFailed(
        translation_domain=DOMAIN,
        translation_key=error.translation_key,
        translation_placeholders=error.translation_placeholders,
    )
