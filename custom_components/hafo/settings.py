"""What a forecast is set to, as its config entry stores it."""

from typing import NotRequired, TypedDict

type Input = list[str]
"""Equations for the same thing. Each tells what it was, what it is going to be, or both.

Where several know the same time, the first of them counts.
"""


class AdvancedSettings(TypedDict):
    """The settings that most forecasts can do without. A limit is a number, or one of the ``LIMIT_`` choices."""

    lowest: float | str
    highest: float | str
    context_days: int


class Settings(TypedDict):
    """The settings of a forecast.

    A forecast only has those in its forecaster's ``setting_names`` and
    ``advanced_settings``, so a forecaster can read the ones it names there.
    """

    forecast_type: str
    outputs: list[str]
    inputs: NotRequired[list[Input]]
    history_days: int
    forecast_days: int
    advanced: AdvancedSettings
