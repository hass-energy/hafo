"""Config flow for Home Assistant Forecaster integration."""

from collections.abc import Callable, Mapping
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util
import voluptuous as vol

from .const import (
    CONF_FORECAST_DAYS,
    CONF_FORECAST_TYPE,
    CONF_HISTORY_DAYS,
    CONF_INPUTS,
    CONF_OUTPUTS,
    DEFAULT_FORECAST_DAYS,
    DEFAULT_HISTORY_DAYS,
    DOMAIN,
    EQUATION_DOMAINS,
    FORECAST_TYPE_BOOSTED_TREES,
    FORECAST_TYPE_CHRONOS_3,
    FORECAST_TYPE_HISTORICAL_SHIFT,
    FORECAST_TYPE_REGRESSION,
    FORECAST_TYPE_SIMILAR_DAYS,
    FORECAST_TYPE_TYPICAL_WEEK,
)
from .coordinator import async_get_problems
from .equation import with_names
from .errors import ForecastError, Reason, async_describe
from .frontend import EquationsSelector, async_register_frontend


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
    FORECAST_TYPE_REGRESSION: (CONF_INPUTS, CONF_OUTPUTS, CONF_FORECAST_DAYS),
    FORECAST_TYPE_CHRONOS_3: (CONF_INPUTS, CONF_OUTPUTS, CONF_FORECAST_DAYS),
    FORECAST_TYPE_SIMILAR_DAYS: (CONF_INPUTS, CONF_OUTPUTS, CONF_FORECAST_DAYS),
    FORECAST_TYPE_BOOSTED_TREES: (CONF_INPUTS, CONF_OUTPUTS, CONF_FORECAST_DAYS),
}


def _schema(settings: Mapping[str, Any]) -> vol.Schema:
    """Return the fields of a type of forecast, filled in with its current settings."""
    equations = EquationsSelector({"domains": list(EQUATION_DOMAINS)})
    fields: dict[str, tuple[Callable[..., vol.Marker], Any, Any]] = {
        CONF_INPUTS: (vol.Optional, [], equations),
        CONF_OUTPUTS: (vol.Required, [], equations),
        CONF_HISTORY_DAYS: (vol.Required, DEFAULT_HISTORY_DAYS, _days(30)),
        CONF_FORECAST_DAYS: (vol.Required, DEFAULT_FORECAST_DAYS, _days(14)),
    }
    schema: dict[vol.Marker, Any] = {}
    for name in FIELDS[settings[CONF_FORECAST_TYPE]]:
        marker, default, field = fields[name]
        schema[marker(name, default=settings.get(name, default))] = field
    return vol.Schema(schema)


async def _async_check(hass: HomeAssistant, settings: Mapping[str, Any]) -> tuple[dict[str, str], dict[str, str]]:
    """Return the form's error when the settings can't be forecast with, and the words that go with it."""
    if not settings[CONF_OUTPUTS]:
        errors = {"": ForecastError(Reason.NO_OUTPUTS)}
    else:
        _, errors = await async_get_problems(hass, settings, dt_util.utcnow())
    if not errors:
        return {}, {"problem": ""}
    equation, error = next(iter(errors.items()))
    field = CONF_INPUTS if equation in settings.get(CONF_INPUTS, []) else CONF_OUTPUTS
    return {field: "equation"}, {"problem": await async_describe(hass, error)}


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

    async def async_step_regression(self, _user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Add up the effects of the time and the inputs."""
        self._type = FORECAST_TYPE_REGRESSION
        return await self.async_step_settings()

    async def async_step_chronos_3(self, _user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Use what a network learned from many other series."""
        self._type = FORECAST_TYPE_CHRONOS_3
        return await self.async_step_settings()

    async def async_step_boosted_trees(self, _user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Learn steps and combinations of the time and the inputs."""
        self._type = FORECAST_TYPE_BOOSTED_TREES
        return await self.async_step_settings()

    async def async_step_similar_days(self, _user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Average the past days most like the coming one."""
        self._type = FORECAST_TYPE_SIMILAR_DAYS
        return await self.async_step_settings()

    async def async_step_settings(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose what to forecast."""
        settings = {CONF_FORECAST_TYPE: self._type, **(user_input or {})}
        errors: dict[str, str] = {}
        placeholders = {"problem": ""}
        if user_input is not None:
            errors, placeholders = await _async_check(self.hass, settings)
            if not errors:
                self._async_abort_entries_match(settings)
                title = ", ".join(with_names(self.hass, output) for output in settings[CONF_OUTPUTS])
                return self.async_create_entry(title=title, data=settings)
        return self.async_show_form(
            step_id="settings",
            data_schema=_schema(settings),
            errors=errors,
            description_placeholders=placeholders,
        )


class HafoOptionsFlow(OptionsFlow):
    """Handle options flow for Home Assistant Forecaster."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change everything about a forecast."""
        await async_register_frontend(self.hass)
        settings = {**self.config_entry.data, **self.config_entry.options, **(user_input or {})}
        errors: dict[str, str] = {}
        placeholders = {"problem": ""}
        if user_input is not None:
            errors, placeholders = await _async_check(self.hass, settings)
            if not errors:
                return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=_schema(settings),
            errors=errors,
            description_placeholders=placeholders,
        )
