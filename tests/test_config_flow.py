"""Tests for the forms that set up and change a forecast."""

from typing import Any  # noqa: TID251 (which keys a step's result has depends on its type)

from homeassistant.config_entries import SOURCE_USER, ConfigEntryState, ConfigFlowResult
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.hafo.const import DOMAIN
from custom_components.hafo.coordinator import create_forecaster
from custom_components.hafo.forecasters import FORECASTERS
from custom_components.hafo.settings import Settings

from .recorder import ADVANCED, NOW, async_add_sensor, async_setup_forecast

EQUATION = "sensor.load - sensor.ac"


@pytest.fixture(autouse=True)
async def sensors(recorded_hass: HomeAssistant) -> None:
    """Provide sensors with history, and one without."""
    await async_add_sensor(recorded_hass, "sensor.load", [2.0] * 520, name="Load")
    await async_add_sensor(recorded_hass, "sensor.ac", [500.0] * 520, name="AC", unit="W")
    await async_add_sensor(recorded_hass, "sensor.new", name="New")


def _shown(result: ConfigFlowResult) -> dict[str, Any]:
    """Return a step's result as a plain dictionary, as which keys it has depends on its type."""
    return {**result}


async def _create(hass: HomeAssistant, values: dict[str, Any], kind: str = "historical_shift") -> dict[str, Any]:
    menu = _shown(await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER}))
    assert menu["type"] is FlowResultType.MENU
    form = _shown(await hass.config_entries.flow.async_configure(menu["flow_id"], {"next_step_id": kind}))
    assert (form["type"], form["errors"]) == (FlowResultType.FORM, {})
    return _shown(await hass.config_entries.flow.async_configure(form["flow_id"], values))


async def _open_settings(hass: HomeAssistant, entry_id: str, kind: str | None = None) -> dict[str, Any]:
    """Return the form that changes a forecast, after choosing another forecaster if there is one."""
    options = hass.config_entries.options
    step = _shown(await options.async_init(entry_id))
    assert step["menu_options"] == ["settings", "forecaster"]
    for choice in ("settings",) if kind is None else ("forecaster", kind):
        step = _shown(await options.async_configure(step["flow_id"], {"next_step_id": choice}))
    assert (step["type"], step["errors"]) == (FlowResultType.FORM, {})
    return step


async def test_create(hass: HomeAssistant) -> None:
    """Blank and repeated outputs are dropped, and the forecast is named after the rest."""
    created = await _create(hass, {"outputs": [" sensor.load ", "", EQUATION, "sensor.load"], "history_days": 3.0})
    await hass.async_block_till_done()

    assert created["type"] is FlowResultType.CREATE_ENTRY
    assert created["title"] == "Load, Load - AC"
    assert created["data"] == {
        "forecast_type": "historical_shift",
        "outputs": ["sensor.load", EQUATION],
        "history_days": 3,
        "advanced": ADVANCED,
    }


@pytest.mark.parametrize(
    ("kind", "settings"),
    [
        ("historical_shift", {"history_days": 1}),
        ("typical_week", {"forecast_days": 2}),
        ("regression", {"forecast_days": 2, "inputs": [["sensor.ac / 2"]]}),
        ("similar_days", {"forecast_days": 2, "inputs": [["sensor.ac / 2"]]}),
        ("boosted_trees", {"forecast_days": 2, "inputs": [["sensor.ac / 2"]]}),
    ],
)
async def test_each_type_has_its_own_settings(hass: HomeAssistant, kind: str, settings: dict[str, Any]) -> None:
    """A type only asks for what it uses, and forecasts with it."""
    created = await _create(hass, {"outputs": ["sensor.load"], **settings}, kind)
    await hass.async_block_till_done()
    assert created["data"] == {"forecast_type": kind, "outputs": ["sensor.load"], **settings, "advanced": ADVANCED}
    state = hass.states.get("sensor.load_forecast")
    assert state is not None
    assert len(state.attributes["forecast"]) == 24 * next(iter(settings.values()))
    assert {key: state.attributes[key] for key in settings} == settings
    assert state.attributes["forecast_type"] == kind


@pytest.mark.parametrize(
    ("outputs", "problem"),
    [
        ([], "Add at least one output."),
        (["sensor.load", "sensor.load -"], "The equation isn't finished."),
        (["sensor.new"], "The recorder has no hourly statistics for sensor.new."),
    ],
)
async def test_outputs_that_cannot_be_forecast(hass: HomeAssistant, outputs: list[str], problem: str) -> None:
    """The form says what is wrong, and keeps what was entered."""
    form = await _create(hass, {"outputs": outputs, "history_days": 3})
    assert (form["type"], form["errors"]) == (FlowResultType.FORM, {"outputs": "equation"})
    assert form["description_placeholders"] == {"problem": problem}
    assert form["data_schema"]({}) == {"outputs": outputs, "history_days": 3, "advanced": ADVANCED}


async def test_blank_and_repeated_inputs(hass: HomeAssistant) -> None:
    """They are left out."""
    hass.states.async_set("sensor.ac", "1", {"unit_of_measurement": "W", "forecast": [{"time": NOW, "value": 1}]})
    inputs = [
        ["sensor.ac", "", "sensor.ac * 2", "sensor.ac "],
        [" "],
        [],
        ["sensor.ac"],
    ]
    created = await _create(hass, {"outputs": ["sensor.load"], "forecast_days": 1, "inputs": inputs}, "regression")
    await hass.async_block_till_done()
    assert created["data"]["inputs"] == [["sensor.ac", "sensor.ac * 2"], ["sensor.ac"]]


async def test_limits_that_cross(hass: HomeAssistant) -> None:
    """The form says so, and keeps them."""
    limits = {"lowest": 5, "highest": -5}
    form = await _create(hass, {"outputs": ["sensor.load"], "history_days": 3, "advanced": limits})
    assert form["errors"] == {"advanced": "equation"}
    assert form["description_placeholders"] == {"problem": "The lowest value has to be below the highest."}
    assert form["data_schema"]({})["advanced"] == limits


@pytest.mark.parametrize(("lowest", "choice"), [("auto", "auto"), ("none", "none"), (0.0, "number"), (-2.5, "number")])
async def test_the_form_shows_what_a_limit_is(hass: HomeAssistant, lowest: str | float, choice: str) -> None:
    """The element can't tell from the value alone, and takes 0 for one that was never set."""
    advanced = {"lowest": lowest, "highest": "auto"}
    entry = await async_setup_forecast(hass, ["sensor.load"], advanced=advanced)
    form = await _open_settings(hass, entry.entry_id)
    shown = {str(marker): marker.default() for marker in form["data_schema"].schema}["advanced"]["lowest"]
    assert shown["active_choice"] == choice
    assert shown == {"auto": "auto", "none": "none", "number": 0, choice: lowest, "active_choice": choice}
    assert form["data_schema"]({})["advanced"] == advanced


async def test_a_forecast_stays_within_its_limits(hass: HomeAssistant) -> None:
    """That goes for its likely range as well, and they can be changed."""
    values = {"outputs": ["sensor.load - 5"], "history_days": 3, "advanced": {"lowest": 0, "highest": "none"}}
    created = await _create(hass, values)
    await hass.async_block_till_done()

    def forecast() -> list[dict[str, Any]]:
        state = hass.states.get("sensor.load_5_forecast")
        assert state is not None
        return state.attributes["forecast"]

    assert {point[key] for point in forecast() for key in ("value", "p10", "p50", "p90")} == {0}
    form = await _open_settings(hass, created["result"].entry_id)
    await hass.config_entries.options.async_configure(form["flow_id"], {**values, "advanced": ADVANCED})
    await hass.async_block_till_done()
    assert {point["value"] for point in forecast()} == {-3}


@pytest.mark.parametrize(
    ("settings", "field", "problem"),
    [
        (
            {"inputs": [["sensor.new"]]},
            "inputs",
            "sensor.new has neither hourly statistics nor an hourly forecast that HAFO can read.",
        ),
        (
            {"inputs": [["sensor.ac", "weather.home.temperature"]]},
            "inputs",
            "weather.home.temperature has neither hourly statistics nor an hourly forecast that HAFO can read.",
        ),
        (
            {"outputs": ["sensor.recent"]},
            "outputs",
            "sensor.recent has 2 days of hourly statistics in the last 365 days, and this needs 14.",
        ),
    ],
)
async def test_history_that_is_not_enough_to_learn_from(
    hass: HomeAssistant, settings: dict[str, Any], field: str, problem: str
) -> None:
    """The form points at the field that has the problem."""
    await async_add_sensor(hass, "sensor.recent", [1.0] * 50, name="Recent")
    form = await _create(hass, {"outputs": ["sensor.load"], "forecast_days": 2, **settings}, "regression")
    assert form["errors"] == {field: "equation"}
    assert form["description_placeholders"] == {"problem": problem}


@pytest.mark.parametrize("kind", FORECASTERS)
async def test_every_type_can_be_chosen(hass: HomeAssistant, kind: str) -> None:
    """What the form asks for is what the forecaster needs."""
    menu = _shown(await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER}))
    assert menu["menu_options"] == list(FORECASTERS)
    form = _shown(await hass.config_entries.flow.async_configure(menu["flow_id"], {"next_step_id": kind}))
    settings: dict[str, Any] = form["data_schema"]({})
    assert set(settings) == set(FORECASTERS[kind].setting_names())
    assert create_forecaster(hass, Settings(forecast_type=kind, **settings)).horizon > 0


async def test_the_same_forecast_twice(hass: HomeAssistant) -> None:
    """Only a forecast with other settings makes sense."""
    await async_setup_forecast(hass, ["sensor.load"])
    again = await _create(hass, {"outputs": ["sensor.load"], "history_days": 7})
    assert (again["type"], again["reason"]) == (FlowResultType.ABORT, "already_configured")
    other = await _create(hass, {"outputs": ["sensor.load"], "history_days": 1})
    assert other["type"] is FlowResultType.CREATE_ENTRY


async def test_change(hass: HomeAssistant) -> None:
    """Every setting can be changed, starting from the current ones."""
    entry = await async_setup_forecast(hass, ["sensor.load"])
    form = await _open_settings(hass, entry.entry_id)
    assert form["data_schema"]({}) == {
        "outputs": ["sensor.load"],
        "history_days": 7,
        "advanced": ADVANCED,
    }

    async def submit(**values: Any) -> dict[str, Any]:
        return _shown(await hass.config_entries.options.async_configure(form["flow_id"], values))

    wrong = await submit(outputs=["sensor.new"], history_days=2)
    assert wrong["errors"] == {"outputs": "equation"}
    changed = await submit(outputs=[EQUATION], history_days=2)
    assert changed["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    assert entry.runtime_data.outputs == [EQUATION]
    assert hass.states.async_entity_ids("sensor") == [
        "sensor.load",
        "sensor.ac",
        "sensor.new",
        "sensor.load_ac_forecast",
    ]


async def test_swapping_the_forecaster(hass: HomeAssistant) -> None:
    """The sensor stays, and so do the inputs while there is a forecaster that doesn't use them."""
    inputs = [["sensor.ac"]]
    values = {"outputs": ["sensor.load"], "forecast_days": 2, "inputs": inputs, "advanced": {**ADVANCED, "lowest": 1}}
    entry = (await _create(hass, values, "regression"))["result"]
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    (sensor,) = er.async_entries_for_config_entry(registry, entry.entry_id)
    registry.async_update_entity(sensor.entity_id, new_entity_id="sensor.mine")

    async def swap(kind: str) -> dict[str, Any]:
        """Swap the forecaster without changing what the form shows, and return the attributes of its sensor."""
        form = await _open_settings(hass, entry.entry_id, kind)
        assert set(form["data_schema"]({})) == set(FORECASTERS[kind].setting_names())
        assert entry.runtime_data.settings["forecast_type"] != kind
        done = _shown(await hass.config_entries.options.async_configure(form["flow_id"], {}))
        assert done["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        assert [known.entity_id for known in er.async_entries_for_config_entry(registry, entry.entry_id)] == [
            "sensor.mine"
        ]
        state = hass.states.get("sensor.mine")
        assert state is not None
        assert state.attributes["forecast_type"] == kind
        assert entry.runtime_data.settings["advanced"]["lowest"] == 1
        return {**state.attributes}

    assert (await swap("boosted_trees"))["inputs"] == inputs
    assert "inputs" not in await swap("typical_week")
    repeated = await swap("historical_shift")
    assert "forecast_days" not in repeated
    assert len(repeated["forecast"]) == 7 * 24
    back = await swap("regression")
    assert (back["inputs"], back["forecast_days"]) == (inputs, 2)


async def test_what_can_be_changed(hass: HomeAssistant) -> None:
    """The first menu names the forecaster that there is, and the form the one that was chosen."""
    entry = await async_setup_forecast(hass, ["sensor.load"])
    options = hass.config_entries.options
    menu = _shown(await options.async_init(entry.entry_id))
    assert menu["description_placeholders"] == {"forecaster": "Repeat past days"}
    forecasters = _shown(await options.async_configure(menu["flow_id"], {"next_step_id": "forecaster"}))
    assert forecasters["menu_options"] == list(FORECASTERS)
    form = _shown(await options.async_configure(menu["flow_id"], {"next_step_id": "typical_week"}))
    assert form["description_placeholders"]["forecaster"] == "Typical week"


async def test_a_swapped_forecast_twice(hass: HomeAssistant) -> None:
    """The settings that it only keeps don't make it another one."""
    entry = await async_setup_forecast(hass, ["sensor.load"], forecast_type="regression", forecast_days=2, inputs=[])
    form = await _open_settings(hass, entry.entry_id, "typical_week")
    await hass.config_entries.options.async_configure(form["flow_id"], {})
    await hass.async_block_till_done()
    again = await _create(hass, {"outputs": ["sensor.load"], "forecast_days": 2}, "typical_week")
    assert (again["type"], again["reason"]) == (FlowResultType.ABORT, "already_configured")


async def test_changing_a_forecast_that_could_not_start(hass: HomeAssistant) -> None:
    """It starts at once, rather than when Home Assistant would have tried again."""
    entry = await async_setup_forecast(hass, ["sensor.new"])
    assert entry.state is ConfigEntryState.SETUP_RETRY
    form = await _open_settings(hass, entry.entry_id)
    await hass.config_entries.options.async_configure(form["flow_id"], {"outputs": ["sensor.load"], "history_days": 7})
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


async def test_the_former_settings_of_a_changed_forecast(hass: HomeAssistant) -> None:
    """They can be used again, and its current ones can't."""
    entry = await async_setup_forecast(hass, ["sensor.load"])
    form = await _open_settings(hass, entry.entry_id)
    await hass.config_entries.options.async_configure(form["flow_id"], {"outputs": ["sensor.ac"], "history_days": 7})
    await hass.async_block_till_done()

    again = await _create(hass, {"outputs": ["sensor.ac"], "history_days": 7})
    assert (again["type"], again["reason"]) == (FlowResultType.ABORT, "already_configured")
    former = await _create(hass, {"outputs": ["sensor.load"], "history_days": 7})
    assert former["type"] is FlowResultType.CREATE_ENTRY
