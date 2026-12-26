"""A made-up home with months of recorded history, for the guides to forecast.

Everything in it is computed, from the same random numbers each time, so the
screenshots only change when HAFO or Home Assistant does.
"""

from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.recorder.statistics import async_import_statistics
from homeassistant.components.weather import Forecast
from homeassistant.const import UnitOfEnergy, UnitOfPower, UnitOfTemperature
from homeassistant.core import HomeAssistant
import numpy as np
from numpy.typing import NDArray
from pytest_homeassistant_custom_component.components.recorder.common import async_wait_recording_done

from .weather import async_add_weather

TIME_ZONE = "Australia/Sydney"
CURRENCY = "AUD"
NOW = datetime(2026, 3, 18, 9, 10, tzinfo=ZoneInfo(TIME_ZONE))
"""When everything in the home happens. A Wednesday, in a warm autumn."""

HISTORY_DAYS = 120
WEATHER_DAYS = 5


async def async_add_demo_home(hass: HomeAssistant) -> None:
    """Give Home Assistant the home's sensors, with their history up to the current hour, and its weather forecast."""
    now = NOW.astimezone(ZoneInfo("UTC")).replace(minute=0)
    hours = [now - timedelta(hours=hour) for hour in range(HISTORY_DAYS * 24, 0, -1)]
    power = {"device_class": "power", "state_class": "measurement"}
    sensors: dict[str, dict[str, Any]] = {
        "house_load": {**power, "friendly_name": "House load", "unit_of_measurement": UnitOfPower.KILO_WATT},
        "air_conditioner": {**power, "friendly_name": "Air conditioner", "unit_of_measurement": UnitOfPower.WATT},
        "solar_power": {**power, "friendly_name": "Solar power", "unit_of_measurement": UnitOfPower.KILO_WATT},
        "grid_power": {**power, "friendly_name": "Grid power", "unit_of_measurement": UnitOfPower.KILO_WATT},
        "outdoor_temperature": {
            "device_class": "temperature",
            "state_class": "measurement",
            "friendly_name": "Outdoor temperature",
            "unit_of_measurement": UnitOfTemperature.CELSIUS,
        },
        "electricity_price": {"friendly_name": "Electricity price", "unit_of_measurement": f"{CURRENCY}/kWh"},
    }
    for name, values in _readings(hours).items():
        attributes = sensors[name]
        async_import_statistics(
            hass,
            {
                "has_sum": False,
                "mean_type": StatisticMeanType.ARITHMETIC,
                "name": None,
                "source": "recorder",
                "statistic_id": f"sensor.{name}",
                "unit_class": attributes.get("device_class"),
                "unit_of_measurement": attributes["unit_of_measurement"],
            },
            [{"start": hour, "mean": float(value)} for hour, value in zip(hours, values, strict=True)],
        )
        hass.states.async_set(f"sensor.{name}", f"{values[-1]:.2f}", attributes)
    await async_wait_recording_done(hass)
    ahead = [now + timedelta(hours=hour) for hour in range(WEATHER_DAYS * 24)]
    await async_add_weather(
        hass,
        [
            Forecast(datetime=hour.isoformat(), condition="sunny", native_temperature=round(float(temperature), 1))
            for hour, temperature in zip(ahead, _temperature(_local_hours(ahead), 0), strict=True)
        ],
    )

    _add_solar_forecast(hass)


def _add_solar_forecast(hass: HomeAssistant) -> None:
    """Add a sensor of how much the solar panels will make today and one of tomorrow, like those of Open-Meteo."""
    midnight = NOW.replace(hour=0, minute=0)
    for days, name in enumerate(("today", "tomorrow")):
        times = [midnight + timedelta(days=days, minutes=15 * quarter) for quarter in range(96)]
        watts = 4000 * _sun(np.arange(96) / 4)
        attributes = {
            "device_class": "energy",
            "friendly_name": f"Solar forecast {name}",
            "unit_of_measurement": UnitOfEnergy.KILO_WATT_HOUR,
            "watts": {time.isoformat(): round(float(power)) for time, power in zip(times, watts, strict=True)},
        }
        hass.states.async_set(f"sensor.solar_forecast_{name}", f"{watts.sum() / 4000:.1f}", attributes)


def _sun(hour: NDArray[np.float64]) -> NDArray[np.float64]:
    """Return how strong the sun is at some hours of the day, from 0 to 1."""
    return np.maximum(np.sin((hour - 6) / 13 * np.pi), 0) * ((hour > 5) & (hour < 19))  # noqa: PLR2004 (daylight)


def _local_hours(times: list[datetime]) -> NDArray[np.float64]:
    """Return the hour of the day of each time."""
    return np.array([time.astimezone(ZoneInfo(TIME_ZONE)).hour for time in times], dtype=np.float64)


def _temperature(hour: NDArray[np.float64], weather: NDArray[np.float64] | float) -> NDArray[np.float64]:
    """Return how warm it is at some hours of the day, on days that are warmer than usual by ``weather``."""
    return 21 + weather + 6 * np.sin((hour - 9) / 24 * 2 * np.pi)


def _readings(hours: list[datetime]) -> dict[str, NDArray[np.float64]]:
    """Return the average of each sensor in each hour.

    The air conditioner follows the temperature, the solar panels the sun and
    the clouds, and the rest of the house the time of day and the weekend.
    """
    random = np.random.default_rng(1)
    local = [hour.astimezone(ZoneInfo(TIME_ZONE)) for hour in hours]
    hour = _local_hours(hours)
    weekend = np.array([time.weekday() >= 5 for time in local])  # noqa: PLR2004 (Saturday)
    day = np.array([time.date().toordinal() for time in local])
    day -= day[0]

    # The weather of a day is much like that of the day before
    weather = np.zeros(day[-1] + 1)
    for index in range(1, len(weather)):
        weather[index] = 0.75 * weather[index - 1] + random.normal(0, 2.5)
    clouds = np.clip(random.beta(2, 2, len(weather)), 0.1, 1)

    def noise(share: float) -> NDArray[np.float64]:
        return np.exp(random.normal(0, share, len(hours)))

    temperature = _temperature(hour, weather[day])
    cooling = 0.25 * np.maximum(temperature - 23, 0) * noise(0.3)
    household = (0.4 + 1.2 * np.exp(-(((hour - 19) / 2.5) ** 2)) + 0.7 * np.exp(-(((hour - 7) / 1.5) ** 2))) * noise(
        0.2
    )
    household += 0.4 * (weekend & (hour > 8))  # noqa: PLR2004 (everybody is up)
    sun = _sun(hour)
    # At night the inverter draws a little power
    solar = np.where(sun > 0, 6 * sun * clouds[day] * noise(0.1), -0.01)
    price = 0.22 + 0.12 * np.exp(-(((hour - 18) / 2) ** 2)) + random.normal(0, 0.02, len(hours))
    price[-200] = 9.4
    return {
        "house_load": household + cooling,
        "air_conditioner": cooling * 1000,
        "solar_power": solar,
        "grid_power": household + cooling - solar,
        "outdoor_temperature": temperature,
        "electricity_price": price,
    }
