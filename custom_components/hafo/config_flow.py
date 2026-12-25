"""Config flow for Home Assistant Forecaster integration."""

from collections.abc import Mapping
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util
import voluptuous as vol

from .calendar import epoch_hour
from .const import (
    CONF_FORECAST_DAYS,
    CONF_FORECAST_TYPE,
    CONF_HISTORY_DAYS,
    CONF_OUTPUTS,
    DEFAULT_FORECAST_DAYS,
    DEFAULT_HISTORY_DAYS,
    DOMAIN,
    EQUATION_DOMAINS,
    FORECAST_TYPE_HISTORICAL_SHIFT,
    FORECAST_TYPE_TYPICAL_WEEK,
)
from .coordinator import create_forecaster
from .equation import with_names
from .errors import ForecastError, Reason, async_describe
from .frontend import EquationsSelector, async_register_frontend
from .history import async_get_history


def _days(maximum: int) -> vol.All:
    """Return a field for a whole number of days."""
    return vol.All(
        selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=1, max=maximum, step=1, mode=selector.NumberSelectorMode.BOX, unit_of_measurement="days"
            )
        ),
        vol.Coerce(int),
    )


# What each type of forecast asks for, in the order it is shown
FIELDS = {
    FORECAST_TYPE_HISTORICAL_SHIFT: (CONF_OUTPUTS, CONF_HISTORY_DAYS),
    FORECAST_TYPE_TYPICAL_WEEK: (CONF_OUTPUTS, CONF_FORECAST_DAYS),
}


def _schema(settings: Mapping[str, Any]) -> vol.Schema:
    """Return the fields of a type of forecast, filled in with its current settings."""
    fields: dict[str, tuple[Any, Any]] = {
        CONF_OUTPUTS: ([], EquationsSelector({"domains": list(EQUATION_DOMAINS)})),
        CONF_HISTORY_DAYS: (DEFAULT_HISTORY_DAYS, _days(30)),
        CONF_FORECAST_DAYS: (DEFAULT_FORECAST_DAYS, _days(14)),
    }
    return vol.Schema(
        {
            vol.Required(name, default=settings.get(name, fields[name][0])): fields[name][1]
            for name in FIELDS[settings[CONF_FORECAST_TYPE]]
        }
    )


async def _async_problem(hass: HomeAssistant, settings: Mapping[str, Any]) -> str | None:
    """Return why settings can't be forecast with in words, or None when they can."""
    if not settings[CONF_OUTPUTS]:
        return await async_describe(hass, ForecastError(Reason.NO_OUTPUTS))
    hours = create_forecaster(settings).history_hours
    history = await async_get_history(hass, settings[CONF_OUTPUTS], epoch_hour(dt_util.utcnow()) - hours, hours)
    for result in history.values():
        if isinstance(result, ForecastError):
            return await async_describe(hass, result)
    return None


class HafoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Home Assistant Forecaster."""

    VERSION = 2

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> "HafoOptionsFlow":  # noqa: ARG004
        """Get the options flow for this handler."""
        return HafoOptionsFlow()

    def __init__(self) -> None:
        """Initialize without a type of forecast."""
        self._type = ""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:  # noqa: ARG002
        """Choose how to forecast."""
        await async_register_frontend(self.hass)
        return self.async_show_menu(step_id="user", menu_options=list(FIELDS))

    async def async_step_historical_shift(self, _user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Repeat past days."""
        self._type = FORECAST_TYPE_HISTORICAL_SHIFT
        return await self.async_step_settings()

    async def async_step_typical_week(self, _user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Average past weeks."""
        self._type = FORECAST_TYPE_TYPICAL_WEEK
        return await self.async_step_settings()

    async def async_step_settings(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose what to forecast."""
        settings = {CONF_FORECAST_TYPE: self._type, **(user_input or {})}
        problem: str | None = None
        if user_input is not None:
            problem = await _async_problem(self.hass, settings)
            if problem is None:
                if any({**entry.data, **entry.options} == settings for entry in self._async_current_entries()):
                    return self.async_abort(reason="already_configured")
                title = ", ".join(with_names(self.hass, output) for output in settings[CONF_OUTPUTS])
                return self.async_create_entry(title=title, data=settings)
        return self.async_show_form(
            step_id="settings",
            data_schema=_schema(settings),
            errors={CONF_OUTPUTS: "equation"} if problem else {},
            description_placeholders={"problem": problem or ""},
        )


class HafoOptionsFlow(OptionsFlow):
    """Handle options flow for Home Assistant Forecaster."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change everything about a forecast."""
        await async_register_frontend(self.hass)
        settings = {**self.config_entry.data, **self.config_entry.options, **(user_input or {})}
        problem: str | None = None
        if user_input is not None:
            problem = await _async_problem(self.hass, settings)
            if problem is None:
                return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=_schema(settings),
            errors={CONF_OUTPUTS: "equation"} if problem else {},
            description_placeholders={"problem": problem or ""},
        )
