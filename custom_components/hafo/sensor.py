"""Sensor platform for Home Assistant Forecaster."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.components.sensor.const import DEVICE_CLASS_UNITS
from homeassistant.const import ATTR_DEVICE_CLASS
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import (
    ATTR_FORECAST,
    ATTR_INTERPOLATION_MODE,
    ATTR_LAST_UPDATED,
    ATTR_OUTPUT,
    CONF_FORECAST_DAYS,
    CONF_FORECAST_TYPE,
    CONF_HISTORY_DAYS,
    CONF_INPUTS,
    INTERPOLATION_MODE_PREVIOUS,
)
from .coordinator import ForecastCoordinator, HafoConfigEntry
from .equation import entities_in, with_names

# Settings that are attributes of the sensors too
SHOWN_SETTINGS = (CONF_FORECAST_TYPE, CONF_INPUTS, CONF_HISTORY_DAYS, CONF_FORECAST_DAYS)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HafoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up a sensor for each output, and remove those of outputs that are gone."""
    coordinator = entry.runtime_data
    sensors = [HafoForecastSensor(coordinator, output) for output in coordinator.outputs]
    registry = er.async_get(hass)
    for known in er.async_entries_for_config_entry(registry, entry.entry_id):
        if known.unique_id not in {sensor.unique_id for sensor in sensors}:
            registry.async_remove(known.entity_id)
    async_add_entities(sensors)


class HafoForecastSensor(CoordinatorEntity[ForecastCoordinator], SensorEntity):
    """Sensor that provides the forecast of one output."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:crystal-ball"
    # The whole series changes every hour and is far larger than the recorder keeps
    _unrecorded_attributes = frozenset({ATTR_FORECAST})

    def __init__(self, coordinator: ForecastCoordinator, output: str) -> None:
        """Initialize the forecast sensor of an output."""
        super().__init__(coordinator)
        self._output = output
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{output}"
        self._update()

    @property
    def available(self) -> bool:
        """Return whether the output was forecast."""
        return super().available and self._output in self.coordinator.data

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        self._update()
        super()._handle_coordinator_update()

    def _update(self) -> None:
        """Set the sensor's name, state and attributes from the latest forecast."""
        self._attr_name = f"{with_names(self.coordinator.hass, self._output)} Forecast"
        result = self.coordinator.data.get(self._output)
        if result is None:
            return
        now = dt_util.now()
        begun = [point for point in result.forecast if point.time <= now]
        self._attr_native_value = (begun[-1] if begun else result.forecast[0]).value
        self._attr_native_unit_of_measurement = result.unit
        self._attr_device_class = self._device_class(result.unit)
        settings = self.coordinator.settings
        # HAEO reads the forecast in this format
        self._attr_extra_state_attributes = {
            ATTR_OUTPUT: self._output,
            **{key: settings[key] for key in SHOWN_SETTINGS if key in settings},
            ATTR_LAST_UPDATED: result.generated_at.isoformat(),
            ATTR_INTERPOLATION_MODE: INTERPOLATION_MODE_PREVIOUS,
            ATTR_FORECAST: [
                {"time": point.time.isoformat(), "value": point.value, **point.quantiles} for point in result.forecast
            ],
        }

    def _device_class(self, unit: str | None) -> SensorDeviceClass | None:
        """Return the device class the output's entities share, when it can be in the forecast's unit."""
        states = [self.coordinator.hass.states.get(entity_id) for entity_id in entities_in(self._output)]
        classes = {state.attributes.get(ATTR_DEVICE_CLASS) if state else None for state in states}
        try:
            device_class = SensorDeviceClass(classes.pop()) if len(classes) == 1 else None
        except ValueError:
            return None
        allowed = DEVICE_CLASS_UNITS.get(device_class) if device_class else None
        return device_class if allowed is None or unit in allowed else None
