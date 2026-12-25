"""The Home Assistant Forecaster integration."""

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .const import (
    CONF_FORECAST_TYPE,
    CONF_HISTORY_DAYS,
    CONF_OUTPUTS,
    DEFAULT_HISTORY_DAYS,
    DOMAIN,
    FORECAST_TYPE_CHRONOS_3,
)
from .coordinator import ForecastCoordinator, HafoConfigEntry
from .frontend import async_register_frontend
from .model import model_path

PLATFORMS: list[Platform] = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: HafoConfigEntry) -> bool:
    """Set up Home Assistant Forecaster from a config entry."""
    await async_register_frontend(hass)
    coordinator = ForecastCoordinator(hass, entry)
    await coordinator.async_start()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(async_update_listener))
    return True


async def async_update_listener(hass: HomeAssistant, entry: HafoConfigEntry) -> None:
    """Reload a forecast whose settings or title changed."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: HafoConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_migrate_entry(hass: HomeAssistant, entry: HafoConfigEntry) -> bool:
    """Turn the one source entity of a version 1 entry into a list of outputs, keeping its sensor."""
    if entry.version == 1:
        source: str = entry.data["source_entity"]

        @callback
        def rename(sensor: er.RegistryEntry) -> dict[str, str]:
            return {"new_unique_id": f"{sensor.config_entry_id}_{source}"}

        await er.async_migrate_entries(hass, entry.entry_id, rename)
        settings = {**entry.data, **entry.options}
        hass.config_entries.async_update_entry(
            entry,
            data={
                CONF_FORECAST_TYPE: settings[CONF_FORECAST_TYPE],
                CONF_OUTPUTS: [source],
                CONF_HISTORY_DAYS: int(settings.get(CONF_HISTORY_DAYS, DEFAULT_HISTORY_DAYS)),
            },
            options={},
            unique_id=None,
            version=2,
        )
    return True


async def async_remove_entry(hass: HomeAssistant, entry: HafoConfigEntry) -> None:  # noqa: ARG001
    """Remove the model along with the last forecast that uses it."""
    kinds = {other.data[CONF_FORECAST_TYPE] for other in hass.config_entries.async_entries(DOMAIN)}
    if FORECAST_TYPE_CHRONOS_3 not in kinds:
        await hass.async_add_executor_job(lambda: model_path(hass).unlink(missing_ok=True))
