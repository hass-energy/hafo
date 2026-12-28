"""Show in the form what is known of an input or an output, before a forecast is made with it."""

from typing import Any, Final  # noqa: TID251 (Home Assistant's type of a message)

from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.decorators import async_response, require_admin, websocket_command
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
import numpy as np
import voluptuous as vol

from .calendar import HOURS_PER_DAY, SECONDS_PER_HOUR, Calendar, Floats, epoch_hour
from .const import DOMAIN
from .history import async_get_history
from .inputs import async_get_inputs, entities_used
from .settings import Input

# What is shown
PAST_HOURS: Final = 7 * HOURS_PER_DAY
HOURS_AHEAD: Final = 7 * HOURS_PER_DAY
# What the usual pattern is found from, which has to go further back than the hours ahead
HISTORY_HOURS: Final = 28 * HOURS_PER_DAY


async def async_preview_input(hass: HomeAssistant, equations: Input) -> dict[str, object] | None:
    """Return the values of an input in the hours around now, or None when nothing tells what it was."""
    now = epoch_hour(dt_util.utcnow())
    history = await async_get_history(hass, entities_used(equations), now - HISTORY_HOURS, HISTORY_HOURS)
    calendar = Calendar.build(now - HISTORY_HOURS, HISTORY_HOURS + HOURS_AHEAD)
    found, _ = await async_get_inputs(hass, [equations], history, calendar, now)
    if not found:
        return None
    known = found[0]
    return {
        "start": (now - PAST_HOURS) * SECONDS_PER_HOUR,
        "past": _as_json(known.past[-PAST_HOURS:]),
        "ahead": _as_json(known.row[HISTORY_HOURS:]),
        "sources": list(known.sources),
        "unit": known.unit,
    }


def _as_json(values: Floats) -> list[float | None]:
    """Return values with None for those that are unknown."""
    return [float(value) if np.isfinite(value) else None for value in values]


@websocket_command(
    {vol.Required("type"): f"{DOMAIN}/preview_input", vol.Required("input"): vol.All([str], vol.Length(min=1))}
)
@require_admin
@async_response
async def websocket_preview_input(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Answer the form with what is known of an input."""
    connection.send_result(msg["id"], await async_preview_input(hass, msg["input"]))
