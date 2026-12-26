"""Fill the recorder with history."""

from collections.abc import Sequence
from datetime import datetime

from homeassistant.components.recorder.models import StatisticData, StatisticMeanType
from homeassistant.components.recorder.statistics import async_import_statistics
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
import numpy as np
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import async_wait_recording_done

from custom_components.hafo.calendar import Floats, epoch_hour, hour_time
from custom_components.hafo.const import DOMAIN

ADVANCED = {"lowest": "auto", "highest": "auto"}
"""The advanced settings of a forecast that leaves them as they are."""

NOW = datetime(2026, 6, 15, 12, 10, tzinfo=dt_util.UTC)


async def async_add_sensor(
    hass: HomeAssistant,
    entity_id: str,
    values: Sequence[float] | Floats = (),
    *,
    name: str,
    unit: str | None = "kW",
    kind: str = "power",
) -> None:
    """Give a sensor a state, and long-term statistics that end at the current hour, leaving out NaN."""
    hass.states.async_set(entity_id, "1.0", {"unit_of_measurement": unit, "device_class": kind, "friendly_name": name})
    first = epoch_hour(dt_util.utcnow()) - len(values)
    rows: list[StatisticData] = [
        {"start": dt_util.as_utc(hour_time(first + hour)), "mean": float(value)}
        for hour, value in enumerate(values)
        if np.isfinite(value)
    ]
    if rows:
        async_import_statistics(
            hass,
            {
                "has_sum": False,
                "mean_type": StatisticMeanType.ARITHMETIC,
                "name": None,
                "source": "recorder",
                "statistic_id": entity_id,
                "unit_class": kind,
                "unit_of_measurement": unit,
            },
            rows,
        )
    await async_wait_recording_done(hass)


async def async_setup_forecast(hass: HomeAssistant, outputs: list[str], **settings: object) -> MockConfigEntry:
    """Set up a forecast that repeats past days."""
    data = {
        "forecast_type": "historical_shift",
        "outputs": outputs,
        "history_days": 7,
        "advanced": ADVANCED,
        **settings,
    }
    entry = MockConfigEntry(domain=DOMAIN, title="Forecast", version=2, data=data)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
