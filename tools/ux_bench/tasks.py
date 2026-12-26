"""What the model is asked to do in the demo home, and how that is checked."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import permutations

from custom_components.hafo.const import CONF_ADVANCED, CONF_FORECAST_TYPE
from custom_components.hafo.forecasters import FORECASTERS

ANY = tuple(FORECASTERS)
WITH_INPUTS = tuple(name for name, forecaster in FORECASTERS.items() if forecaster.uses_inputs)

type Settings = Mapping[str, object]


@dataclass(frozen=True)
class Task:
    """A goal, and the only forecast that there should be afterwards."""

    goal: str
    settings: Settings
    """What its settings should be. Of several values in a tuple, any one will do."""
    existing: Settings | None = None
    """The settings of a forecast that is there from the start, and has to be changed rather than replaced."""


def _in_any_order(*equations: str) -> tuple[list[str], ...]:
    """Return every order that equations can be in."""
    return tuple(map(list, permutations(equations)))


TASKS = {
    "house_load": Task(
        goal="Forecast how much power your house will use over the next 3 days, without your air conditioner's share."
        " How hot it is outside makes a difference to it, and your weather service knows how hot it is going to be.",
        settings={
            CONF_FORECAST_TYPE: WITH_INPUTS,
            "inputs": [_in_any_order("sensor.outdoor_temperature", "weather.home.temperature")],
            "outputs": ["sensor.house_load - sensor.air_conditioner"],
            "forecast_days": 3,
        },
    ),
    "solar": Task(
        goal="Forecast the power of your solar panels for the next 5 days, based on all of your history."
        " At night the sensor reads slightly below zero, but the forecast should never be negative.",
        settings={CONF_FORECAST_TYPE: ANY, "outputs": ["sensor.solar_power"], "forecast_days": 5, "lowest": 0},
    ),
    "price": Task(
        goal="Forecast your electricity price for the next 2 days."
        " The sensor once showed 9.40 by mistake. Your price is never above 1, so nothing above that should count.",
        settings={CONF_FORECAST_TYPE: ANY, "outputs": ["sensor.electricity_price"], "forecast_days": 2, "highest": 1},
    ),
    "repeat": Task(
        goal="Forecast your grid power by simply assuming that the past 14 days will happen again.",
        settings={CONF_FORECAST_TYPE: "historical_shift", "outputs": ["sensor.grid_power"], "history_days": 14},
    ),
    "change": Task(
        goal="You already have a forecast of your house load."
        " Make it look 7 days ahead, and let it take the outdoor temperature into account.",
        existing={CONF_FORECAST_TYPE: "regression", "outputs": ["sensor.house_load"]},
        settings={
            CONF_FORECAST_TYPE: WITH_INPUTS,
            "inputs": [
                (
                    ["sensor.outdoor_temperature"],
                    _in_any_order("sensor.outdoor_temperature", "weather.home.temperature"),
                )
            ],
            "outputs": ["sensor.house_load"],
            "forecast_days": 7,
        },
    ),
    "sun": Task(
        goal="Forecast your grid power over the next 2 days. How much your solar panels make has a big influence on it,"
        " and you have a solar forecast for today and one for tomorrow.",
        settings={
            CONF_FORECAST_TYPE: WITH_INPUTS,
            "inputs": [
                _in_any_order("sensor.solar_power", "sensor.solar_forecast_today", "sensor.solar_forecast_tomorrow")
            ],
            "outputs": ["sensor.grid_power"],
            "forecast_days": 2,
        },
    ),
    "swap": Task(
        goal="You already have a forecast of your grid power, and your battery reads the sensor that it has."
        " Make that forecast simply assume that the past 14 days will happen again, and keep its sensor.",
        existing={
            CONF_FORECAST_TYPE: "regression",
            "inputs": [["sensor.solar_power"]],
            "outputs": ["sensor.grid_power"],
        },
        settings={CONF_FORECAST_TYPE: "historical_shift", "outputs": ["sensor.grid_power"], "history_days": 14},
    ),
    "unlimit": Task(
        goal="Your forecast of your solar power never goes above 3 kW, because it was set up that way."
        " You now have more panels, so remove that limit. It should still never be negative.",
        existing={
            CONF_FORECAST_TYPE: "similar_days",
            "outputs": ["sensor.solar_power"],
            CONF_ADVANCED: {"lowest": 0, "highest": 3},
        },
        settings={
            CONF_FORECAST_TYPE: ANY,
            "outputs": ["sensor.solar_power"],
            "lowest": 0,
            "highest": ("auto", "none"),
        },
    ),
}


def find_problems(task: Task, forecasts: Sequence[Settings], *, replaced: bool = False) -> list[str]:
    """Return what is wrong with the forecasts that there are afterwards, or with replacing the one there was."""
    if len(forecasts) != 1:
        return [f"There should be one forecast, but there are {len(forecasts)}"]
    if replaced:
        return ["The forecast should have been changed, but was replaced by a new one"]
    advanced = forecasts[0].get(CONF_ADVANCED)
    found = {**forecasts[0], **(advanced if isinstance(advanced, Mapping) else {})}
    return [
        f"{name} should be {wanted!r}, but is {found.get(name)!r}"
        for name, wanted in task.settings.items()
        if not _matches(wanted, found.get(name))
    ]


def _matches(wanted: object, found: object) -> bool:
    if isinstance(wanted, tuple):
        return any(_matches(item, found) for item in wanted)
    if isinstance(wanted, list) and isinstance(found, list):
        return len(wanted) == len(found) and all(map(_matches, wanted, found))
    if isinstance(wanted, str) and isinstance(found, str):
        # Spaces don't matter in an equation
        return wanted.replace(" ", "") == found.replace(" ", "")
    return found == wanted
