"""Config flow for Home Assistant Forecaster integration."""

from collections.abc import Mapping
from functools import partial
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util
import voluptuous as vol

from .calendar import epoch_hour
from .const import (
    CONF_ADVANCED,
    CONF_FORECAST_DAYS,
    CONF_FORECAST_TYPE,
    CONF_HIGHEST,
    CONF_HISTORY_DAYS,
    CONF_LOWEST,
    CONF_OUTPUTS,
    DEFAULT_FORECAST_DAYS,
    DEFAULT_HISTORY_DAYS,
    DOMAIN,
    EQUATION_DOMAINS,
)
from .coordinator import create_forecaster
from .equation import with_names
from .errors import ForecastError, Reason, async_describe
from .forecasters import FORECASTERS
from .frontend import EquationsSelector, async_register_frontend
from .history import Limits, async_get_history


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


def _advanced() -> section:
    """Return the fields that most forecasts can do without, which start out hidden."""
    number = selector.NumberSelector(selector.NumberSelectorConfig(step="any", mode=selector.NumberSelectorMode.BOX))
    return section(
        vol.Schema({vol.Optional(CONF_LOWEST): number, vol.Optional(CONF_HIGHEST): number}), {"collapsed": True}
    )


def _schema(settings: Mapping[str, Any]) -> vol.Schema:
    """Return the fields of a type of forecast, filled in with its current settings."""
    fields: dict[str, tuple[Any, Any]] = {
        CONF_OUTPUTS: ([], EquationsSelector({"domains": list(EQUATION_DOMAINS)})),
        CONF_HISTORY_DAYS: (DEFAULT_HISTORY_DAYS, _days(30)),
        CONF_FORECAST_DAYS: (DEFAULT_FORECAST_DAYS, _days(14)),
        CONF_ADVANCED: ({}, _advanced()),
    }
    return vol.Schema(
        {
            vol.Required(name, default=settings.get(name, fields[name][0])): fields[name][1]
            for name in FORECASTERS[settings[CONF_FORECAST_TYPE]].setting_names()
        }
    )


async def _async_problem(hass: HomeAssistant, settings: Mapping[str, Any]) -> str | None:
    """Return why settings can't be forecast with in words, or None when they can."""
    if not settings[CONF_OUTPUTS]:
        return await async_describe(hass, ForecastError(Reason.NO_OUTPUTS))
    hours, outputs = create_forecaster(settings).history_hours, settings[CONF_OUTPUTS]
    limits = dict.fromkeys(outputs, Limits.from_settings(settings))
    history = await async_get_history(hass, outputs, epoch_hour(dt_util.utcnow()) - hours, hours, limits)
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
        """Initialize with a step for each type of forecast, which the menu goes to."""
        self._type = ""
        for forecast_type in FORECASTERS:
            setattr(self, f"async_step_{forecast_type}", partial(self._async_choose, forecast_type))

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:  # noqa: ARG002
        """Choose how to forecast."""
        await async_register_frontend(self.hass)
        return self.async_show_menu(step_id="user", menu_options=list(FORECASTERS))

    async def _async_choose(self, forecast_type: str, _user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Go on with the settings of a type of forecast."""
        self._type = forecast_type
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
