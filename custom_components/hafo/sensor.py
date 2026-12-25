"""Sensor platform for Home Assistant Forecaster."""

import logging
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import (
    ATTR_FORECAST,
    ATTR_HISTORY_DAYS,
    ATTR_INTERPOLATION_MODE,
    ATTR_LAST_UPDATED,
    ATTR_SOURCE_ENTITY,
    CONF_SOURCE_DEVICE_CLASS,
    CONF_SOURCE_UNIT,
    INTERPOLATION_MODE_PREVIOUS,
)
from .coordinator import ForecasterCoordinator
from .forecasters.historical_shift import ForecastResult

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up HAFO sensors based on a config entry."""
    coordinator: ForecasterCoordinator = entry.runtime_data

    entities: list[SensorEntity] = [
        HafoForecastSensor(coordinator),
    ]

    async_add_entities(entities)


class HafoForecastSensor(CoordinatorEntity[ForecasterCoordinator], SensorEntity):
    """Sensor that provides forecast data from historical statistics."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    # The whole series changes every hour and is far larger than the recorder keeps
    _unrecorded_attributes = frozenset({ATTR_FORECAST})

    def __init__(self, coordinator: ForecasterCoordinator) -> None:
        """Initialize the forecast sensor.

        Args:
            coordinator: The data update coordinator

        """
        super().__init__(coordinator)

        # Set up entity attributes
        self._attr_unique_id = f"{coordinator.entry.entry_id}_forecast"
        self._attr_name = f"{coordinator.entry.title} Forecast"
        self._attr_icon = "mdi:crystal-ball"

        self._source_entity = coordinator.source_entity

        # Load stored unit/device_class from config entry (survives restarts)
        self._load_stored_source_attributes()

        # Try to update from source entity if available
        self._update_from_source_entity()

    def _load_stored_source_attributes(self) -> None:
        """Load stored unit and device class from config entry."""
        entry = self.coordinator.entry
        if stored_unit := entry.data.get(CONF_SOURCE_UNIT):
            self._attr_native_unit_of_measurement = stored_unit
        if stored_device_class := entry.data.get(CONF_SOURCE_DEVICE_CLASS):
            try:
                self._attr_device_class = SensorDeviceClass(stored_device_class)
            except ValueError:
                _LOGGER.warning("Invalid stored device class: %s", stored_device_class)

    def _update_from_source_entity(self) -> None:
        """Update sensor attributes from the source entity and persist them."""
        source_state = self.coordinator.hass.states.get(self._source_entity)
        if not source_state:
            return

        unit = source_state.attributes.get("unit_of_measurement")
        device_class = source_state.attributes.get("device_class")

        # Update attributes if present
        if unit:
            self._attr_native_unit_of_measurement = unit
        if device_class:
            self._attr_device_class = device_class

        # Check if we need to update the stored values in config entry
        entry = self.coordinator.entry
        stored_unit = entry.data.get(CONF_SOURCE_UNIT)
        stored_device_class = entry.data.get(CONF_SOURCE_DEVICE_CLASS)

        if unit != stored_unit or device_class != stored_device_class:
            # Update the config entry with new values
            new_data = {**entry.data}
            if unit:
                new_data[CONF_SOURCE_UNIT] = unit
            if device_class:
                new_data[CONF_SOURCE_DEVICE_CLASS] = device_class

            self.coordinator.hass.config_entries.async_update_entry(entry, data=new_data)

    @property
    def native_value(self) -> float | None:  # type: ignore[override]
        """Return the forecast for the current hour, or the nearest one when none covers it."""
        result = self.coordinator.data
        if result is None or not result.forecast:
            return None

        now = dt_util.now()
        started = [point for point in result.forecast if point.time <= now]
        return started[-1].value if started else result.forecast[0].value

    @property
    def extra_state_attributes(self) -> dict[str, Any]:  # type: ignore[override]
        """Return additional state attributes including the full forecast."""
        result = self.coordinator.data

        attrs: dict[str, Any] = {
            ATTR_SOURCE_ENTITY: self._source_entity,
            ATTR_HISTORY_DAYS: self.coordinator.history_days,
        }

        if result is not None:
            attrs[ATTR_LAST_UPDATED] = result.generated_at.isoformat()
            attrs[ATTR_INTERPOLATION_MODE] = INTERPOLATION_MODE_PREVIOUS
            attrs[ATTR_FORECAST] = self._format_forecast(result)

        return attrs

    def _format_forecast(self, result: ForecastResult) -> list[dict[str, Any]]:
        """Format the forecast for the state attribute.

        Returns forecast in HAEO-compatible format:
        [{"time": "ISO8601", "value": float}, ...]
        """
        return [
            {
                "time": point.time.isoformat(),
                "value": point.value,
            }
            for point in result.forecast
        ]

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        # Update attributes from source entity in case they changed
        self._update_from_source_entity()
        super()._handle_coordinator_update()
