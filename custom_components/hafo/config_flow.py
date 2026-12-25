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
    CONF_FORECAST_TYPE,
    CONF_HISTORY_DAYS,
    CONF_OUTPUTS,
    DEFAULT_HISTORY_DAYS,
    DOMAIN,
    EQUATION_DOMAINS,
    FORECAST_TYPE_HISTORICAL_SHIFT,
)
from .coordinator import create_forecaster
from .equation import with_names
from .errors import ForecastError, Reason, async_describe
from .frontend import EquationsSelector, async_register_frontend
from .history import async_get_history


def _schema(current: Mapping[str, Any]) -> vol.Schema:
    """Return the fields of a forecast, filled in with its current settings."""
    return vol.Schema(
        {
            vol.Required(CONF_OUTPUTS, default=current.get(CONF_OUTPUTS, [])): EquationsSelector(
                {"domains": list(EQUATION_DOMAINS)}
            ),
            vol.Required(CONF_HISTORY_DAYS, default=current.get(CONF_HISTORY_DAYS, DEFAULT_HISTORY_DAYS)): vol.All(
                selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=1,
                        max=30,
                        step=1,
                        mode=selector.NumberSelectorMode.BOX,
                        unit_of_measurement="days",
                    )
                ),
                vol.Coerce(int),
            ),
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

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose what to forecast."""
        await async_register_frontend(self.hass)
        problem: str | None = None
        if user_input is not None:
            settings = {CONF_FORECAST_TYPE: FORECAST_TYPE_HISTORICAL_SHIFT, **user_input}
            problem = await _async_problem(self.hass, settings)
            if problem is None:
                if any({**entry.data, **entry.options} == settings for entry in self._async_current_entries()):
                    return self.async_abort(reason="already_configured")
                title = ", ".join(with_names(self.hass, output) for output in settings[CONF_OUTPUTS])
                return self.async_create_entry(title=title, data=settings)
        return self.async_show_form(
            step_id="user",
            data_schema=_schema(user_input or {}),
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
