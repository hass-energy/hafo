"""Sensor platform for Home Assistant Forecaster."""

from typing import Any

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

# The ends of the likely range that have a sensor, and what they are called
ENDS = {"p10": "10%", "p90": "90%"}

# Settings that are attributes of the sensors too
SHOWN_SETTINGS = (CONF_FORECAST_TYPE, CONF_INPUTS, CONF_HISTORY_DAYS, CONF_FORECAST_DAYS)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HafoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors of each output, and remove those of outputs that are gone."""
    coordinator = entry.runtime_data
    sensors = [HafoForecastSensor(coordinator, output, end) for output in coordinator.outputs for end in (None, *ENDS)]
    registry = er.async_get(hass)
    for known in er.async_entries_for_config_entry(registry, entry.entry_id):
        if known.unique_id not in {sensor.unique_id for sensor in sensors}:
            registry.async_remove(known.entity_id)
    async_add_entities(sensors)


class HafoForecastSensor(CoordinatorEntity[ForecastCoordinator], SensorEntity):
    """Sensor that provides the forecast of one output, or one end of the range it is likely to be in."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:crystal-ball"
    # The whole series changes every hour and is far larger than the recorder keeps
    _unrecorded_attributes = frozenset({ATTR_FORECAST})

    def __init__(self, coordinator: ForecastCoordinator, output: str, end: str | None) -> None:
        """Initialize the forecast sensor of an output, or of the end of its range that has the given key."""
        super().__init__(coordinator)
        self._output = output
        self._end = end
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{output}"
        if end is not None:
            # An equation can't have a colon, so this is never another output's
            self._attr_unique_id += f":{end}"
            self._attr_entity_registry_enabled_default = False
        self._points: list[dict[str, Any]] = []
        self._update()

    @property
    def available(self) -> bool:
        """Return whether the output was forecast."""
        return super().available and bool(self._points)

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        self._update()
        super()._handle_coordinator_update()

    def _update(self) -> None:
        """Set the sensor's name, state and attributes from the latest forecast."""
        name = f"{with_names(self.coordinator.hass, self._output)} Forecast"
        self._attr_name = f"{name} {ENDS[self._end]}" if self._end else name
        result = self.coordinator.data.get(self._output)
        points = result.forecast if result else []
        if self._end is None:
            self._points = [
                {"time": point.time.isoformat(), "value": point.value, **point.quantiles} for point in points
            ]
        else:
            points = [point for point in points if self._end in point.quantiles]
            self._points = [{"time": point.time.isoformat(), "value": point.quantiles[self._end]} for point in points]
        if result is None or not points:
            return
        now = dt_util.now()
        begun = sum(point.time <= now for point in points)
        self._attr_native_value = self._points[max(begun - 1, 0)]["value"]
        self._attr_native_unit_of_measurement = result.unit
        self._attr_device_class = self._device_class(result.unit)
        settings = self.coordinator.settings
        # HAEO reads the forecast in this format
        self._attr_extra_state_attributes = {
            ATTR_OUTPUT: self._output,
            **{key: settings[key] for key in SHOWN_SETTINGS if key in settings},
            ATTR_LAST_UPDATED: result.generated_at.isoformat(),
            ATTR_INTERPOLATION_MODE: INTERPOLATION_MODE_PREVIOUS,
            ATTR_FORECAST: self._points,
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
