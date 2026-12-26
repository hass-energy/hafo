"""Config flow for Home Assistant Forecaster integration."""

from collections.abc import Callable, Iterable, Mapping
from functools import partial
from typing import Any  # noqa: TID251 (Home Assistant's type of what a form submits)

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util
import voluptuous as vol

from .const import (
    CONF_ADVANCED,
    CONF_CONTEXT_DAYS,
    CONF_FORECAST_DAYS,
    CONF_FORECAST_TYPE,
    CONF_HIGHEST,
    CONF_HISTORY_DAYS,
    CONF_INPUTS,
    CONF_LOWEST,
    CONF_OUTPUTS,
    DEFAULT_CONTEXT_DAYS,
    DEFAULT_FORECAST_DAYS,
    DEFAULT_HISTORY_DAYS,
    DOMAIN,
    EQUATION_DOMAINS,
    INPUT_DOMAINS,
    LIMIT_AUTO,
    LIMIT_NONE,
    LIMIT_NUMBER,
)
from .coordinator import async_get_problems
from .equation import with_names
from .errors import ForecastError, Reason, async_describe
from .forecasters import FORECASTERS, Forecaster, settings_in_use
from .forecasters.limits import Limits
from .frontend import EquationsSelector, InputsSelector, async_register_frontend
from .published import FORECAST_ATTRIBUTES
from .settings import Settings


def _days(maximum: int, *, minimum: int = 1) -> vol.All:
    """Return a field for a whole number of days."""
    return vol.All(
        selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=minimum, max=maximum, step=1, mode=selector.NumberSelectorMode.BOX, unit_of_measurement="days"
            )
        ),
        vol.Coerce(int),
    )


def _advanced(names: Iterable[str]) -> section:
    """Return the fields that most forecasts can do without, which start out hidden, with a forecaster's own first."""
    own: dict[str, tuple[Any, Any]] = {
        # As much as Chronos-3 can be shown is 341 days, at four steps an hour
        CONF_CONTEXT_DAYS: (DEFAULT_CONTEXT_DAYS, _days(341, minimum=7)),
    }
    fields = {vol.Required(name, default=own[name][0]): own[name][1] for name in names}
    # Selectors inside of a choice have to be written out, as it can't validate with their objects.
    # Without a label, the first two would show their value beneath the choices.
    choices: dict[str, selector.ChooseSelectorChoiceConfig] = {
        LIMIT_AUTO: {"selector": {"constant": {"value": LIMIT_AUTO, "label": ""}}},
        LIMIT_NONE: {"selector": {"constant": {"value": LIMIT_NONE, "label": ""}}},
        LIMIT_NUMBER: {"selector": {"number": {"mode": "box", "step": "any"}}},
    }
    limit = selector.ChooseSelector(selector.ChooseSelectorConfig(choices=choices, translation_key="limit"))
    limits = {vol.Required(name, default=LIMIT_AUTO): limit for name in (CONF_LOWEST, CONF_HIGHEST)}
    return section(vol.Schema({**fields, **limits}), {"collapsed": True})


def _schema(settings: Mapping[str, Any]) -> vol.Schema:
    """Return the fields of a type of forecast, filled in with its current settings."""
    forecaster = FORECASTERS[settings[CONF_FORECAST_TYPE]]
    advanced = _advanced(forecaster.advanced_settings)
    # Those that the forecast had with another forecaster can be other ones
    current = {name: settings.get(CONF_ADVANCED, {}).get(name, value) for name, value in advanced.schema({}).items()}
    shown = {**settings, CONF_ADVANCED: _with_choices(current)}
    equations = EquationsSelector({"domains": list(EQUATION_DOMAINS)})
    inputs = InputsSelector({"domains": list(INPUT_DOMAINS), "forecast_attributes": list(FORECAST_ATTRIBUTES)})
    fields: dict[str, tuple[Callable[..., vol.Marker], Any, Any]] = {
        CONF_INPUTS: (vol.Optional, [], inputs),
        CONF_OUTPUTS: (vol.Required, [], equations),
        CONF_HISTORY_DAYS: (vol.Required, DEFAULT_HISTORY_DAYS, _days(30)),
        CONF_FORECAST_DAYS: (vol.Required, DEFAULT_FORECAST_DAYS, _days(14)),
        CONF_ADVANCED: (vol.Required, {}, advanced),
    }
    schema: dict[vol.Marker, Any] = {}
    for name in forecaster.setting_names():
        marker, default, field = fields[name]
        schema[marker(name, default=shown.get(name, default))] = field
    return vol.Schema(schema)


def _with_choices(advanced: Mapping[str, Any]) -> dict[str, Any]:
    """Return the advanced settings with the choice that each limit is, as the form can't tell from its value."""
    limits: dict[str, Any] = {}
    for name in (CONF_LOWEST, CONF_HIGHEST):
        value = advanced[name]
        choice = value if value in (LIMIT_AUTO, LIMIT_NONE) else LIMIT_NUMBER
        # What each choice starts with, as the form doesn't fill in one that is chosen
        values = {LIMIT_AUTO: LIMIT_AUTO, LIMIT_NONE: LIMIT_NONE, LIMIT_NUMBER: 0}
        limits[name] = {**values, choice: value, "active_choice": choice}
    return {**advanced, **limits}


def _asks_for_more(forecaster: type[Forecaster], submitted: Mapping[str, Any]) -> bool:
    """Return whether a forecaster has settings that weren't in the form that was submitted."""
    advanced = submitted[CONF_ADVANCED]
    return not (
        submitted.keys() >= {*forecaster.setting_names()} and advanced.keys() >= {*forecaster.advanced_settings}
    )


def _limits_error(settings: Settings) -> ForecastError | None:
    """Return why the lowest and highest can't be used, or None when they can."""
    limits = Limits.from_settings(settings)
    if limits.lowest is not None and limits.highest is not None and limits.lowest >= limits.highest:
        return ForecastError(Reason.LIMITS_CROSSED)
    return None


async def _async_check(hass: HomeAssistant, settings: Settings) -> tuple[dict[str, str], dict[str, str]]:
    """Return the form's error when the settings can't be forecast with, and the words that go with it."""
    field, error = CONF_ADVANCED, _limits_error(settings)
    if error is None:
        field, error = await _async_equations_error(hass, settings)
    if error is None:
        return {}, {"problem": ""}
    return {field: "equation"}, {"problem": await async_describe(hass, error)}


async def _async_equations_error(hass: HomeAssistant, settings: Settings) -> tuple[str, ForecastError | None]:
    """Return why the outputs can't be forecast from the inputs, if they can't, and which of the two that is about."""
    if not settings[CONF_OUTPUTS]:
        return CONF_OUTPUTS, ForecastError(Reason.NO_OUTPUTS)
    _, errors = await async_get_problems(hass, settings, dt_util.utcnow())
    for equation, error in errors.items():
        return CONF_OUTPUTS if equation in settings[CONF_OUTPUTS] else CONF_INPUTS, error
    return CONF_OUTPUTS, None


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
        if await async_register_frontend(self.hass):
            return self.async_abort(reason="reload_page")
        return self.async_show_menu(step_id="user", menu_options=list(FORECASTERS))

    async def _async_choose(self, forecast_type: str, _user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Go on with the settings of a type of forecast."""
        self._type = forecast_type
        return await self.async_step_settings()

    async def async_step_settings(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose what to forecast."""
        settings: dict[str, Any] = {CONF_FORECAST_TYPE: self._type, **(user_input or {})}
        errors: dict[str, str] = {}
        placeholders = {"problem": ""}
        if user_input is not None:
            errors, placeholders = await _async_check(self.hass, Settings(**settings))
            if not errors:
                current = [{**entry.data, **entry.options} for entry in self._async_current_entries()]
                if settings in map(settings_in_use, current):
                    return self.async_abort(reason="already_configured")
                title = ", ".join(with_names(self.hass, output) for output in settings[CONF_OUTPUTS])
                return self.async_create_entry(title=title, data=settings)
        return self.async_show_form(
            step_id="settings",
            data_schema=_schema(settings),
            errors=errors,
            description_placeholders=placeholders,
        )


class HafoOptionsFlow(OptionsFlowWithReload):
    """Handle options flow for Home Assistant Forecaster, and start the forecast again with what changed."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Change everything about a forecast, and keep the inputs and days that its new forecaster doesn't have."""
        await async_register_frontend(self.hass)
        settings = {**self.config_entry.data, **self.config_entry.options, **(user_input or {})}
        errors: dict[str, str] = {}
        placeholders = {"problem": ""}
        if user_input is not None:
            forecaster = FORECASTERS[settings[CONF_FORECAST_TYPE]]
            own = (*forecaster.advanced_settings, CONF_LOWEST, CONF_HIGHEST)
            settings[CONF_ADVANCED] = {name: value for name, value in user_input[CONF_ADVANCED].items() if name in own}
            if _asks_for_more(forecaster, user_input):
                errors = {CONF_FORECAST_TYPE: "more_settings"}
            else:
                errors, placeholders = await _async_check(self.hass, Settings(**settings_in_use(settings)))
            if not errors:
                return self.async_create_entry(data=settings)
        forecast_type = selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=list(FORECASTERS),
                mode=selector.SelectSelectorMode.DROPDOWN,
                translation_key=CONF_FORECAST_TYPE,
            )
        )
        choice = {vol.Required(CONF_FORECAST_TYPE, default=settings[CONF_FORECAST_TYPE]): forecast_type}
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({**choice, **_schema(settings).schema}),
            errors=errors,
            description_placeholders=placeholders,
        )
