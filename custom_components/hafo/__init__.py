"""The Home Assistant Forecaster integration."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .const import (
    CONF_ADVANCED,
    CONF_FORECAST_TYPE,
    CONF_HIGHEST,
    CONF_HISTORY_DAYS,
    CONF_LOWEST,
    CONF_OUTPUTS,
    DEFAULT_HISTORY_DAYS,
    DOMAIN,
    LIMIT_AUTO,
)
from .coordinator import ForecastCoordinator, HafoConfigEntry
from .downloads import async_remove_download
from .forecasters import FORECASTERS, Download
from .frontend import async_register_frontend

PLATFORMS: list[Platform] = [Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: HafoConfigEntry) -> bool:
    """Set up Home Assistant Forecaster from a config entry."""
    await async_register_frontend(hass)
    coordinator = ForecastCoordinator(hass, entry)
    await coordinator.async_start()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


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
                CONF_ADVANCED: {CONF_LOWEST: LIMIT_AUTO, CONF_HIGHEST: LIMIT_AUTO},
            },
            options={},
            unique_id=None,
            version=2,
        )
    return True


async def async_remove_entry(hass: HomeAssistant, entry: HafoConfigEntry) -> None:
    """Remove the file that the forecast used, or all of them with the last forecast, unless another one needs it.

    One that was changed to another forecaster leaves its file, as it can be changed back.
    """
    others = hass.config_entries.async_entries(DOMAIN)
    unused = {_download_of(entry)} if others else {forecaster.download for forecaster in FORECASTERS.values()}
    for download in unused - {_download_of(other) for other in others}:
        if download is not None:
            await async_remove_download(hass, download)


def _download_of(entry: ConfigEntry) -> Download | None:
    """Return the file that a forecast needs, if any."""
    forecaster = FORECASTERS.get({**entry.data, **entry.options}[CONF_FORECAST_TYPE])
    return forecaster.download if forecaster else None
