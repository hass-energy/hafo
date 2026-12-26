"""Tests that everything shown in the forms has words."""

import json
from pathlib import Path

from custom_components.hafo.equation import Fault
from custom_components.hafo.errors import Reason
from custom_components.hafo.forecasters import FORECASTERS

ROOT = Path(__file__).parent.parent
ENGLISH = json.loads((ROOT / "custom_components/hafo/translations/en.json").read_text())


def test_every_error_has_a_message() -> None:
    """An error is shown in words."""
    assert {*Fault, *Reason} == set(ENGLISH["exceptions"])


def test_every_forecaster_has_words() -> None:
    """Each can be chosen by a name, with a line about it, and all of its settings have a label."""
    menu, form = (ENGLISH["config"]["step"][step] for step in ("user", "settings"))
    assert set(FORECASTERS) == set(menu["menu_options"]) == set(menu["menu_option_descriptions"])
    settings = {name for forecaster in FORECASTERS.values() for name in forecaster.setting_names()}
    sections = form["sections"]
    assert settings == {*form["data"], *sections}
    for fields in (form, *sections.values()):
        assert set(fields.get("data_description", ())) <= set(fields["data"])


def test_the_first_step_has_a_description() -> None:
    """Hassfest asks for one from every helper, and only runs in CI."""
    assert ENGLISH["config"]["step"]["user"]["description"]


def test_both_flows_use_the_same_words() -> None:
    """Changing a forecast shows the same menu and fields as creating it."""
    create, change = (ENGLISH[flow]["step"] for flow in ("config", "options"))
    for part in ("menu_options", "menu_option_descriptions"):
        assert create["user"][part] == change["forecaster"][part]
    for part in ("data", "data_description", "sections"):
        assert create["settings"][part] == change["settings"][part]


def test_the_form_elements_use_the_same_words() -> None:
    """The elements carry their own copy of their strings, for when translations haven't loaded."""
    strings = json.loads((ROOT / "frontend/hafo-selectors/strings.json").read_text())
    assert {name: ENGLISH["selector"][name] for name in strings} == strings
