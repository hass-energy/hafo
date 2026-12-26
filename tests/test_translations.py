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
    """Each can be chosen by a name, with a line about it, and all of its settings are explained."""
    menu, form = (ENGLISH["config"]["step"][step] for step in ("user", "settings"))
    assert set(FORECASTERS) == set(menu["menu_options"]) == set(menu["menu_option_descriptions"])
    settings = {name for forecaster in FORECASTERS.values() for name in forecaster.setting_names()}
    sections = form["sections"]
    assert settings == {*form["data"], *sections}
    for fields in (form, *sections.values()):
        assert set(fields["data"]) == set(fields["data_description"])


def test_both_forms_use_the_same_words() -> None:
    """Changing a forecast shows the same fields as creating it, after a list of the menu's forecasters."""
    create, change = ENGLISH["config"]["step"]["settings"], ENGLISH["options"]["step"]["init"]
    for part in ("data", "data_description", "sections"):
        assert {name: words for name, words in change[part].items() if name != "forecast_type"} == create[part]
    assert ENGLISH["selector"]["forecast_type"]["options"] == ENGLISH["config"]["step"]["user"]["menu_options"]


def test_the_form_elements_use_the_same_words() -> None:
    """The elements carry their own copy of their strings, for when translations haven't loaded."""
    strings = json.loads((ROOT / "frontend/hafo-selectors/strings.json").read_text())
    assert {name: ENGLISH["selector"][name] for name in strings} == strings
