"""Why a forecast can't be made, in words the user can act on."""

from enum import StrEnum

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.translation import async_get_translations

from .const import DOMAIN
from .equation import Fault


class Reason(StrEnum):
    """Why something can't be forecast, other than an equation that can't be read."""

    NO_OUTPUTS = "no_outputs"
    NO_HISTORY = "no_history"
    NOTHING_KNOWN = "nothing_known"
    INPUT_WITHOUT_HISTORY = "input_without_history"
    TOO_LITTLE_HISTORY = "too_little_history"
    DOWNLOADING = "downloading"
    DOWNLOAD_FAILED = "download_failed"
    INCOMPATIBLE_UNITS = "incompatible_units"
    LIMITS_CROSSED = "limits_crossed"


class ForecastError(HomeAssistantError):
    """A forecast can't be made."""

    def __init__(self, reason: Reason | Fault, **placeholders: str) -> None:
        """Initialize with the reason and what the message mentions."""
        super().__init__(translation_domain=DOMAIN, translation_key=reason, translation_placeholders=placeholders)


async def async_describe(hass: HomeAssistant, error: ForecastError) -> str:
    """Return an error in words.

    An error only words itself once its integration is set up, which hafo isn't
    while its first forecast is being created.
    """
    messages = await async_get_translations(hass, hass.config.language, "exceptions", [DOMAIN])
    message = messages[f"component.{DOMAIN}.exceptions.{error.translation_key}.message"]
    return message.format(**(error.translation_placeholders or {}))
