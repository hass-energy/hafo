"""A weather entity with a made-up forecast, for the demo home and the tests."""

from typing import override

from homeassistant.components.weather import Forecast, WeatherEntity
from homeassistant.components.weather.const import DATA_COMPONENT, WeatherEntityFeature
from homeassistant.const import UnitOfPrecipitationDepth, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component


class FakeWeather(WeatherEntity):
    """A weather entity with the forecast it is given."""

    _attr_name = "Home"
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_native_precipitation_unit = UnitOfPrecipitationDepth.MILLIMETERS
    _attr_supported_features = WeatherEntityFeature.FORECAST_HOURLY

    def __init__(self, hours: list[Forecast] | None) -> None:
        """Initialize with what it forecasts, the first hour of which is how the weather is now."""
        self._hours = hours
        if hours:
            self._attr_native_temperature = hours[0].get("native_temperature")
            self._attr_condition = hours[0].get("condition")

    @override
    async def async_forecast_hourly(self) -> list[Forecast] | None:
        """Return the forecast."""
        return self._hours


async def async_add_weather(hass: HomeAssistant, hours: list[Forecast] | None) -> None:
    """Add ``weather.home``."""
    await async_setup_component(hass, "weather", {})
    await hass.data[DATA_COMPONENT].async_add_entities([FakeWeather(hours)])
    await hass.async_block_till_done()
