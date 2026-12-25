"""Tests for working out the history of equations."""

from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.recorder.statistics import async_import_statistics
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
import numpy as np
import pytest
from pytest_homeassistant_custom_component.components.recorder.common import async_wait_recording_done

from custom_components.hafo.calendar import Floats, epoch_hour, hour_time
from custom_components.hafo.errors import ForecastError
from custom_components.hafo.history import Limits, Series, async_get_history, evaluate

from .recorder import async_add_sensor

LOAD = np.array([1.0, 2.0, 3.0, 4.0])
AC = np.array([0.0, 500.0, 1000.0, 2000.0])
HISTORY = {
    "sensor.load": Series(LOAD, "kW"),
    "sensor.ac": Series(AC, "W"),
    "sensor.indoor": Series(LOAD * 10, "°C"),
    "sensor.outdoor": Series(LOAD * 18 + 32, "°F"),
    "sensor.count": Series(LOAD),
    "sensor.new": Series(np.full(4, np.nan), "kW"),
}


@pytest.mark.parametrize(
    ("equation", "expected", "unit"),
    [
        pytest.param("sensor.load", LOAD, "kW", id="entity"),
        pytest.param("sensor.load - sensor.ac", LOAD - AC / 1000, "kW", id="converted"),
        pytest.param("sensor.ac + sensor.load", AC + LOAD * 1000, "W", id="first-unit"),
        pytest.param("sensor.load - (sensor.load + 0.5)", np.full(4, -0.5), "kW", id="number-takes-the-unit"),
        pytest.param("1 - -sensor.load", 1 + LOAD, "kW", id="negative"),
        pytest.param("2 * sensor.load / 4", LOAD / 2, "kW", id="scaled"),
        pytest.param("sensor.indoor - sensor.outdoor", np.zeros(4), "°C", id="offset-units"),
        pytest.param("sensor.ac / sensor.load", AC / 1000 / LOAD, None, id="share"),
        pytest.param("1 / sensor.load", 1 / LOAD, None, id="nameless-unit"),
        pytest.param("sensor.count + 1", LOAD + 1, None, id="no-unit"),
        pytest.param("sensor.load / sensor.ac", [np.nan, 4, 3, 2], None, id="divided-by-zero"),
    ],
)
def test_equations(equation: str, expected: Floats, unit: str | None) -> None:
    """Values are converted where they meet, and the result says which unit it is in."""
    found = evaluate(equation, HISTORY)
    np.testing.assert_allclose(found.values, expected, atol=1e-9)
    assert found.unit == unit


@pytest.mark.parametrize(
    ("equation", "reason"),
    [
        ("sensor.load - sensor.outdoor", "incompatible_units"),
        ("sensor.load / sensor.outdoor", "incompatible_units"),
        ("sensor.load * sensor.outdoor", "incompatible_units"),
        ("sensor.load - sensor.new", "no_history"),
        ("sensor.load - sensor.gone", "no_history"),
    ],
)
def test_equations_without_a_result(equation: str, reason: str) -> None:
    """A mistake is reported instead of giving a wrong result."""
    with pytest.raises(ForecastError) as raised:
        evaluate(equation, HISTORY)
    assert raised.value.translation_key == reason


async def test_reading_the_recorder(recorded_hass: HomeAssistant) -> None:
    """Hours line up, a missing one is unknown, and one bad equation doesn't spoil the others."""
    await async_add_sensor(recorded_hass, "sensor.load", [9, 1, np.nan, 3], name="Load")
    await async_add_sensor(recorded_hass, "sensor.ac", [1, 1, 1], name="AC", unit="W")
    # A sensor that is now shown in another unit than it was recorded in
    recorded_hass.states.async_set("sensor.ac", "1", {"unit_of_measurement": "kW"})

    start = epoch_hour(dt_util.utcnow()) - 3
    found = await async_get_history(recorded_hass, ["sensor.load + sensor.ac", "sensor.ac", "sensor.load -"], start, 3)

    total, ac, broken = found.values()
    assert isinstance(total, Series)
    np.testing.assert_allclose(total.values, [1.001, np.nan, 3.001])
    assert isinstance(ac, Series)
    assert (ac.values.tolist(), ac.unit) == (pytest.approx([0.001] * 3), "kW")
    assert isinstance(broken, ForecastError)
    assert broken.translation_key == "equation_unfinished"


async def test_readings_a_sensor_was_stuck_on_are_unknown(
    recorded_hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two days of one value among others isn't history to learn from."""
    # Filling the recorder with as many days as it normally takes to judge would be slow
    monkeypatch.setattr("custom_components.hafo.stuck.MIN_DAYS", 5)
    readings = np.random.default_rng(0).normal(size=24 * 7)
    readings[50:98] = 1.5
    await async_add_sensor(recorded_hass, "sensor.load", readings, name="Load")
    start = epoch_hour(dt_util.utcnow()) - len(readings)
    found = (await async_get_history(recorded_hass, ["sensor.load"], start, len(readings)))["sensor.load"]
    assert isinstance(found, Series)
    assert np.flatnonzero(np.isnan(found.values)).tolist() == list(range(50, 98))


@pytest.mark.parametrize(
    ("limits", "expected"),
    [
        ({"lowest": 0.0, "highest": 20.0}, [np.nan, 0, 10.9, np.nan]),
        ({"lowest": 0.0}, [np.nan, 0, 10.9, 6553.5]),
        ({"highest": 20.0}, [-1, 0, 10.9, np.nan]),
        ({}, [-1, 0, 10.9, 6553.5]),
    ],
)
async def test_faults_are_unknown(
    recorded_hass: HomeAssistant, limits: dict[str, float], expected: list[float]
) -> None:
    """Only the user knows that a price of 10.9 is real, and that one of 6553.5 isn't."""
    await async_add_sensor(recorded_hass, "sensor.price", [-1, 0, 10.9, 6553.5], name="Price")
    start = epoch_hour(dt_util.utcnow()) - 4
    real = {"sensor.price": Limits.from_settings({"advanced": limits})}
    equations = ["sensor.price", "sensor.price * 2"]
    found, other = (await async_get_history(recorded_hass, equations, start, 4, real)).values()
    assert isinstance(found, Series)
    np.testing.assert_array_equal(found.values, expected)
    assert isinstance(other, Series)
    assert np.isfinite(other.values).all()


async def test_an_energy_meter_has_no_average(recorded_hass: HomeAssistant) -> None:
    """The recorder only keeps a meter's total, which isn't mistaken for readings."""
    start = epoch_hour(dt_util.utcnow()) - 1
    async_import_statistics(
        recorded_hass,
        {
            "has_sum": True,
            "mean_type": StatisticMeanType.NONE,
            "name": None,
            "source": "recorder",
            "statistic_id": "sensor.meter",
            "unit_class": "energy",
            "unit_of_measurement": "kWh",
        },
        [{"start": dt_util.as_utc(hour_time(start)), "state": 5.0, "sum": 5.0}],
    )
    await async_wait_recording_done(recorded_hass)
    found = (await async_get_history(recorded_hass, ["sensor.meter"], start, 1))["sensor.meter"]
    assert isinstance(found, ForecastError)
    assert found.translation_key == "no_history"
