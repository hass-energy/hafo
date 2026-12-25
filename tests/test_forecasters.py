"""Tests for the forecasters."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from homeassistant.util import dt as dt_util
import numpy as np
import pytest

from custom_components.hafo.calendar import Calendar, Floats, epoch_hour
from custom_components.hafo.forecasters import QUANTILES, Forecaster, Problem
from custom_components.hafo.forecasters.boosted_trees import BoostedTrees
from custom_components.hafo.forecasters.chronos import SPIKE_REACH, Chronos3
from custom_components.hafo.forecasters.features import input_row
from custom_components.hafo.forecasters.historical_shift import HistoricalShift
from custom_components.hafo.forecasters.network import LEVELS, Weights, forecast_quantiles
from custom_components.hafo.forecasters.regression import Regression
from custom_components.hafo.forecasters.similar_days import SimilarDays
from custom_components.hafo.forecasters.spikes import without_spikes
from custom_components.hafo.forecasters.typical_week import TypicalWeek

from .tiny_network import write_tiny_network

SYDNEY = ZoneInfo("Australia/Sydney")


def _problem(calendar: Calendar, output: Floats, *inputs: Floats) -> Problem:
    return Problem(calendar, output, np.array(inputs).reshape(len(inputs), len(calendar)))


@pytest.fixture
def sydney() -> Iterator[None]:
    """Use a time zone whose clocks change."""
    dt_util.set_default_time_zone(SYDNEY)
    yield
    dt_util.set_default_time_zone(dt_util.UTC)


@pytest.mark.usefixtures("sydney")
@pytest.mark.parametrize(
    ("now", "skipped"),
    [
        pytest.param(datetime(2026, 6, 15, 12, tzinfo=SYDNEY), 0, id="usual"),
        pytest.param(datetime(2026, 10, 6, 12, tzinfo=SYDNEY), 1, id="clocks-went-forward"),
        pytest.param(datetime(2026, 4, 7, 12, tzinfo=SYDNEY), 0, id="clocks-went-back"),
    ],
)
def test_shift_repeats_readings_at_the_same_local_time(now: datetime, skipped: int) -> None:
    """The clocks changing during the past week moves nothing but the hour they skipped."""
    shift = HistoricalShift(7)
    calendar = Calendar.build(epoch_hour(now) - shift.history_hours, shift.history_hours + shift.horizon)
    clock = np.array([time.hour for time in calendar.times], dtype=np.float64)

    forecast = shift.forecast(_problem(calendar, clock[: shift.history_hours]))
    values = forecast.values

    assert len(values) == 7 * 24
    assert np.count_nonzero(values != clock[shift.history_hours :]) == skipped


def test_shift_leaves_out_hours_without_a_reading() -> None:
    """A gap in the past is a gap in the forecast."""
    shift = HistoricalShift(1)
    output = np.arange(shift.history_hours, dtype=np.float64)
    output[-20] = np.nan
    forecast = shift.forecast(_problem(Calendar.build(495_000, shift.history_hours + shift.horizon), output))
    np.testing.assert_array_equal(forecast.values, output[-24:])
    np.testing.assert_array_equal(np.isnan(forecast.quantiles), np.tile(np.isnan(output[-24:]), (3, 1)))


START = 495_000
HISTORY = 24 * 120
CALENDAR = Calendar.build(START, HISTORY + 48)
RANDOM = np.random.default_rng(0)
LOAD = 1.0 + 1.5 * (np.abs(CALENDAR.hour - 18) <= 2) + 0.5 * CALENDAR.weekend
# An output that is higher in the evening, and then also harder to forecast
EVENING = np.abs(CALENDAR.hour - 18) <= 2
NOISE = 0.1 + 0.4 * EVENING
NOISY = 2.0 + 2.0 * EVENING + NOISE * RANDOM.normal(size=len(CALENDAR))


def _repeated(output: Floats, quantile: float) -> float:
    """Return the share of hours below a quantile, over two-day forecasts made every other day."""
    shift = HistoricalShift(2)
    below = []
    for origin in range(shift.history_hours, len(output) - shift.horizon, shift.horizon):
        first = origin - shift.history_hours
        calendar = Calendar(START + first, CALENDAR.times[first : origin + shift.horizon])
        rows = shift.forecast(_problem(calendar, output[first:origin])).quantiles
        below.append(output[origin : origin + shift.horizon] < rows[list(QUANTILES.values()).index(quantile)])
    return float(np.mean(below))


@pytest.mark.parametrize("quantile", QUANTILES.values())
def test_the_range_holds_as_often_as_it_says(quantile: float) -> None:
    """An output like its past is below each quantile about as often as it should be."""
    assert _repeated(NOISY, quantile) == pytest.approx(quantile, abs=0.04)


def test_the_range_is_wider_where_the_output_is_harder_to_forecast() -> None:
    """It knows the evening from the rest of the day."""
    forecast = HistoricalShift(2).forecast(_problem(CALENDAR, NOISY[:HISTORY]))
    low, middle, high = forecast.quantiles
    assert (low <= middle).all()
    assert (middle <= high).all()
    evening = EVENING[HISTORY:]
    assert (high - low)[evening].mean() > 3 * (high - low)[~evening].mean()


@pytest.mark.parametrize(
    ("output", "low", "high"),
    [
        pytest.param(np.where(np.arange(HISTORY) % 24 < 12, 0.0, NOISY[:HISTORY]), 0.0, 10.0, id="never-negative"),
        pytest.param(np.full(HISTORY, 3.0), 3.0, 3.0, id="constant"),
    ],
)
def test_the_range_stays_within_what_was_seen(output: Floats, low: float, high: float) -> None:
    """Power that is never negative isn't likely to become it."""
    quantiles = HistoricalShift(2).forecast(_problem(CALENDAR, output)).quantiles
    assert quantiles.min() >= low
    assert quantiles.max() <= high


def test_no_range_without_a_past_to_compare_to() -> None:
    """One day of readings can be repeated, but not how far off that tends to be."""
    output = np.where(np.arange(HISTORY) < HISTORY - 24, np.nan, NOISY[:HISTORY])
    forecast = HistoricalShift(1).forecast(_problem(Calendar(START, CALENDAR.times[: HISTORY + 24]), output))
    assert np.isfinite(forecast.values).all()
    assert np.isnan(forecast.quantiles).all()


def test_hours_that_were_never_compared_use_the_errors_of_all() -> None:
    """Half a day of errors is enough for a range at any time."""
    output = np.where((np.arange(HISTORY) < HISTORY - 24) & (CALENDAR.hour[:HISTORY] > 8), np.nan, NOISY[:HISTORY])
    quantiles = HistoricalShift(1).forecast(_problem(Calendar(START, CALENDAR.times[: HISTORY + 24]), output)).quantiles
    assert np.isfinite(quantiles).all()


def _forecast(forecaster: Forecaster, output: Floats, *inputs: Floats) -> Floats:
    return forecaster.forecast(_problem(CALENDAR, output, *inputs)).values


def _weather() -> Floats:
    """Return a temperature with a daily cycle on top of warm and cool spells."""
    random = np.random.default_rng(0)
    spells = np.zeros(len(CALENDAR))
    for hour in range(1, len(spells)):
        spells[hour] = 0.98 * spells[hour - 1] + random.normal(0, 0.8)
    return 20 + spells + 4 * np.sin(2 * np.pi * np.arange(len(spells)) / 24)


WEATHER = _weather()


def _error(values: Floats, truth: Floats) -> float:
    return float(np.sqrt(np.mean((values - truth) ** 2)))


WITH_INPUTS = [
    pytest.param(SimilarDays(2), id="similar_days"),
    pytest.param(BoostedTrees(2), id="boosted_trees"),
    pytest.param(Regression(2), id="regression"),
]
LEARNING = [pytest.param(TypicalWeek(2), id="typical_week"), *WITH_INPUTS]


@pytest.mark.parametrize("forecaster", LEARNING)
def test_learns_a_daily_and_weekly_pattern(forecaster: Forecaster) -> None:
    """The evening peak and the higher weekends are picked up."""
    assert _error(_forecast(forecaster, LOAD[:HISTORY]), LOAD[HISTORY:]) < 0.2


@pytest.mark.parametrize("forecaster", LEARNING)
def test_gaps_are_left_out_of_what_is_learned(forecaster: Forecaster) -> None:
    """Missing hours, including the latest ones and a lost month, don't end up in the forecast."""
    output = LOAD[:HISTORY].copy()
    output[1000:1700] = np.nan
    output[::13] = np.nan
    output[-6:] = np.nan
    values = _forecast(forecaster, output)
    assert np.isfinite(values).all()
    assert _error(values, LOAD[HISTORY:]) < 0.35


def test_typical_week_leaves_out_hours_it_never_saw() -> None:
    """With half a day of readings, only that half is forecast."""
    output = np.full(HISTORY, np.nan)
    output[-12:] = 1.0
    values = _forecast(TypicalWeek(2), output)
    assert np.isfinite(values).tolist() == [False] * 12 + [True] * 12 + [False] * 12 + [True] * 12


@pytest.mark.parametrize("forecaster", LEARNING)
def test_the_range_is_that_of_the_output(forecaster: Forecaster) -> None:
    """Each quantile is where the randomness of the output puts it."""
    quantiles = forecaster.forecast(_problem(CALENDAR, NOISY[:HISTORY])).quantiles
    for row, deviations in zip(quantiles, (-1.28, 0, 1.28), strict=True):
        expected = (2.0 + 2.0 * EVENING + deviations * NOISE)[HISTORY:]
        assert np.abs((row - expected) / NOISE[HISTORY:]).mean() < 0.4


def test_no_range_from_a_few_readings() -> None:
    """Three days say something about what to expect, but not about how sure that is."""
    output = np.where(np.arange(HISTORY) < HISTORY - 72, np.nan, NOISY[:HISTORY])
    forecast = TypicalWeek(2).forecast(_problem(CALENDAR, output))
    assert np.isfinite(forecast.values).all()
    assert np.isnan(forecast.quantiles).all()


def test_similar_days_needs_most_of_a_day() -> None:
    """Days that are half unknown aren't compared, and without others there is no forecast."""
    output = np.where(CALENDAR.hour[:HISTORY] < 12, np.nan, NOISY[:HISTORY])
    forecast = SimilarDays(2).forecast(_problem(CALENDAR, output))
    assert np.isnan(forecast.values).all()
    assert np.isnan(forecast.quantiles).all()


@pytest.mark.parametrize("forecaster", LEARNING)
def test_one_huge_reading_barely_changes_a_forecast(forecaster: Forecaster) -> None:
    """A price that once jumped to a hundred times its usual level isn't expected to again."""
    spiked = LOAD[:HISTORY].copy()
    spiked[-30:-28] = 250.0
    assert _error(_forecast(forecaster, spiked), LOAD[HISTORY:]) < 0.3


def test_what_rarely_happens_is_not_a_spike_when_nothing_else_does() -> None:
    """A pump that runs for one hour in 200 is all there is to see of it."""
    running = (np.arange(HISTORY) % 200 == 0).astype(np.float64)
    np.testing.assert_array_equal(without_spikes(running), running)


@pytest.mark.parametrize("forecaster", LEARNING)
def test_a_constant_stays_the_same(forecaster: Forecaster) -> None:
    """An output that never changes isn't expected to start."""
    np.testing.assert_allclose(_forecast(forecaster, np.full(HISTORY, 3.0)), 3.0)


@pytest.mark.parametrize("forecaster", WITH_INPUTS)
def test_learns_how_an_input_drives_the_output(forecaster: Forecaster) -> None:
    """An output that rises in the heat is forecast far better with the temperature than without."""
    load = LOAD + 0.4 * np.maximum(WEATHER - 22, 0)
    informed = _forecast(forecaster, load[:HISTORY], WEATHER)
    blind = _forecast(forecaster, load[:HISTORY])
    assert _error(informed, load[HISTORY:]) < 0.6 * _error(blind, load[HISTORY:])


@pytest.mark.parametrize("forecaster", WITH_INPUTS)
def test_an_input_that_was_added_lately(forecaster: Forecaster) -> None:
    """The hours before it had readings aren't taken for hours in which it was on."""
    running = np.repeat(np.random.default_rng(1).random(len(CALENDAR) // 24) < 0.3, 24).astype(np.float64)
    running[HISTORY:] = 1.0
    lately = np.where(np.arange(len(CALENDAR)) < HISTORY - 30 * 24, np.nan, running)
    load = 1.0 + 3.0 * running
    assert _error(_forecast(forecaster, load[:HISTORY], lately), load[HISTORY:]) < 0.6


@pytest.mark.parametrize("forecaster", WITH_INPUTS)
@pytest.mark.parametrize(("scale", "offset"), [(1000.0, -5000.0), (1e-3, 0.0)])
def test_the_unit_makes_no_difference(forecaster: Forecaster, scale: float, offset: float) -> None:
    """Watts instead of kilowatts and Fahrenheit instead of Celsius give the same forecast."""
    load = LOAD + 0.1 * WEATHER
    plain = _forecast(forecaster, load[:HISTORY], WEATHER)
    changed = _forecast(forecaster, load[:HISTORY] * scale + offset, WEATHER * 9 / 5 + 32)
    np.testing.assert_allclose((changed - offset) / scale, plain, atol=0.05)


@pytest.mark.parametrize("forecaster", WITH_INPUTS)
@pytest.mark.parametrize(
    "awkward",
    [
        pytest.param(np.zeros(len(LOAD)), id="constant"),
        pytest.param(np.full(len(LOAD), np.nan), id="never-seen"),
        pytest.param(np.where(np.arange(len(LOAD)) < HISTORY - 24, np.nan, 5.0), id="only-just-added"),
        pytest.param((np.arange(len(LOAD)) % 24 < 12).astype(float), id="on-off"),
        pytest.param(np.where(np.arange(len(LOAD)) % 50 < 25, np.nan, WEATHER), id="half-missing"),
        pytest.param(np.where(np.arange(len(LOAD)) == 100, 1e9, 1.0), id="one-spike"),
    ],
)
def test_an_input_that_cannot_help_does_no_harm(forecaster: Forecaster, awkward: Floats) -> None:
    """The forecast is about as good as without it."""
    values = _forecast(forecaster, LOAD[:HISTORY], awkward)
    assert np.isfinite(values).all()
    assert _error(values, LOAD[HISTORY:]) < 0.35


@pytest.mark.parametrize("forecaster", WITH_INPUTS)
def test_inputs_known_for_only_a_few_days(forecaster: Forecaster) -> None:
    """With just enough readings there is a forecast."""
    output = np.full(HISTORY, np.nan)
    output[-forecaster.min_days * 24 :] = LOAD[HISTORY - forecaster.min_days * 24 : HISTORY]
    assert np.isfinite(_forecast(forecaster, output, WEATHER)).all()


def test_regression_continues_from_the_latest_reading() -> None:
    """An output running above its pattern is forecast to come back to it gradually."""
    random = np.random.default_rng(0)
    drift = np.zeros(HISTORY)
    for hour in range(1, HISTORY):
        drift[hour] = 0.95 * drift[hour - 1] + random.normal(0, 0.1)
    drift[-30:] = np.maximum(drift[-30:], 0.8)
    above = _forecast(Regression(2), LOAD[:HISTORY] + drift) - LOAD[HISTORY:]
    assert above[:3].mean() > above[-12:].mean() + 0.2


def test_an_input_with_a_forecast_keeps_its_past() -> None:
    """Hours past the end of a forecast follow the daily pattern."""
    calendar = Calendar.build(START, 96 + 48)
    history: Floats = np.tile(np.arange(24, dtype=np.float64), 4)
    future = np.where(np.arange(48) < 24, 100.0, np.nan)
    np.testing.assert_array_equal(input_row(history, future, calendar), [*history, *[100.0] * 24, *np.arange(24.0)])


def test_an_input_without_a_forecast_is_replaced_by_its_pattern() -> None:
    """What is learned from the past is what will be known in the future."""
    calendar = Calendar.build(START, 144 + 48)
    history = np.repeat([0.0, 1.0, 2.0, 3.0, 4.0, 5.0], 24)
    row = input_row(history, np.full(48, np.nan), calendar)
    assert np.isnan(row[:48]).all()
    # The average of the three days that end two days earlier
    np.testing.assert_allclose(row[48:].reshape(-1, 24)[:, 0], [0.0, 0.5, 1.0, 2.0, 3.0, 4.0])


@pytest.fixture(scope="module")
def tiny_model(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Provide the weights of a Chronos-3 network that is tiny, and makes no sense of anything."""
    path = tmp_path_factory.mktemp("model") / "tiny.safetensors"
    write_tiny_network(path)
    return path


def _series(past: int, future: int, inputs: int) -> tuple[Floats, Floats]:
    """Return an output and its inputs, with a stretch of each missing."""
    time = np.arange(past + future)
    rows = np.vstack([5 + 2 * np.sin(time / 4), *(20 + number + np.cos(time / 5) for number in range(inputs))])
    rows[0, 3:30] = np.nan
    rows[1:, :25] = np.nan
    rows[0, past:] = np.nan
    return rows[:, :past], rows[:, past:]


@pytest.mark.parametrize(
    ("known", "expected"),
    [
        pytest.param(
            _series(70, 20, 1),
            [[-25.79194, -1045.59326], [5.28767, -5.47118], [70.61817, 6.78319]],
            id="gaps-and-an-input",
        ),
        pytest.param(
            _series(40, 40, 0), [[-17.77885, 0.34732], [5.85942, 7.09098], [23.10712, 93.78989]], id="long-and-alone"
        ),
    ],
)
def test_chronos_answers_like_the_original(
    tiny_model: Path, known: tuple[Floats, Floats], expected: list[list[float]]
) -> None:
    """The answers are those of Amazon's chronos-forecasting 3.0.0 with the same weights."""
    rows = forecast_quantiles(Weights(tiny_model), *known)
    assert rows.shape == (len(LEVELS), known[1].shape[1])
    np.testing.assert_allclose(rows[[0, len(LEVELS) // 2, -1]][:, [0, -1]], expected, rtol=1e-4)
    assert (np.diff(rows, axis=0) >= 0).all()


@pytest.mark.parametrize(
    "output",
    [
        pytest.param(LOAD, id="load"),
        pytest.param(np.maximum(LOAD - 1, 0), id="rests-at-zero"),
        pytest.param(np.full(len(LOAD), 2.0), id="constant"),
        pytest.param(np.where(np.arange(len(LOAD)) < HISTORY - 80, np.nan, LOAD), id="short"),
    ],
)
@pytest.mark.parametrize("days", [2, 14])
def test_chronos_stays_within_what_was_seen(tiny_model: Path, output: Floats, days: int) -> None:
    """Every hour has a value, however little sense the network makes."""
    chronos = Chronos3(days, 56, tiny_model)
    past = output[:HISTORY]
    calendar = Calendar.build(START, HISTORY + chronos.horizon)
    forecast = chronos.forecast(_problem(calendar, past, np.resize(WEATHER, len(calendar))))
    values = np.vstack([forecast.quantiles, forecast.values])
    assert values.shape == (len(QUANTILES) + 1, days * 24)
    assert (np.diff(forecast.quantiles, axis=0) >= 0).all()
    assert values.min() >= np.nanmin(past) - 1e-9
    assert values.max() <= np.nanmax(past) + 1e-9


def test_chronos_is_shown_the_days_it_is_set_to(tiny_model: Path) -> None:
    """What happened before them makes no difference, and what happened in them does."""
    earlier = np.where(np.arange(HISTORY) < HISTORY - 40 * 24, 1.5, LOAD[:HISTORY])
    short, long = (
        [_forecast(Chronos3(2, days, tiny_model), output) for output in (LOAD[:HISTORY], earlier)] for days in (28, 56)
    )
    np.testing.assert_array_equal(short[0], short[1])
    assert _error(long[0], long[1]) > 0


def test_chronos_after_a_spike(tiny_model: Path) -> None:
    """A reading of a hundred times the usual is cut down, but a rare event isn't."""
    chronos = Chronos3(2, 56, tiny_model)
    plain, event, spike, larger = (LOAD[:HISTORY].copy() for _ in range(4))
    event[-500:-494], spike[-500], larger[-500] = 8.0, 250.0, 500.0
    np.testing.assert_allclose(_forecast(chronos, spike), _forecast(chronos, larger), rtol=1e-6)
    np.testing.assert_array_equal(without_spikes(event, SPIKE_REACH), event)
    np.testing.assert_array_equal(without_spikes(plain, SPIKE_REACH), plain)


def test_chronos_with_known_limits(tiny_model: Path) -> None:
    """A spike within what the output can really be is shown in full, and an end that isn't known is still guessed."""

    def difference(**limits: float) -> float:
        settings = {"forecast_days": 2, "advanced": {"context_days": 56, **limits}}
        chronos = replace(Chronos3.from_settings(settings, tiny_model.parent), path=tiny_model)
        spike, larger = LOAD[:HISTORY].copy(), LOAD[:HISTORY].copy()
        spike[-500], larger[-500] = 250.0, 500.0
        return _error(_forecast(chronos, spike), _forecast(chronos, larger))

    assert difference(highest=1000.0) > 0.01
    assert difference(lowest=0.0) == pytest.approx(0, abs=1e-6)


def test_chronos_without_the_latest_readings(tiny_model: Path) -> None:
    """A sensor that went silent ten days ago still has a forecast, from the readings before that."""
    output = np.where(np.arange(HISTORY) < HISTORY - 10 * 24, LOAD[:HISTORY], np.nan)
    assert np.isfinite(_forecast(Chronos3(2, 56, tiny_model), output, WEATHER)).all()


def test_chronos_looks_at_the_future_of_inputs(tiny_model: Path) -> None:
    """A warmer forecast makes a difference."""
    warmer = np.where(np.arange(len(WEATHER)) < HISTORY, WEATHER, WEATHER + 5)
    chronos = Chronos3(2, 56, tiny_model)
    assert not np.allclose(_forecast(chronos, LOAD[:HISTORY], warmer), _forecast(chronos, LOAD[:HISTORY], WEATHER))


def test_no_readings_have_no_spikes() -> None:
    """An output that is still unknown stays that way."""
    unknown = np.full(HISTORY, np.nan)
    np.testing.assert_array_equal(without_spikes(unknown), unknown)
