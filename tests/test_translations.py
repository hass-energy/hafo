"""Tests that everything shown in the forms has words."""

import json
from pathlib import Path
from typing import Any

from custom_components.hafo.config_flow import FIELDS
from custom_components.hafo.equation import Fault
from custom_components.hafo.errors import Reason

ROOT = Path(__file__).parent.parent
ENGLISH: dict[str, Any] = json.loads((ROOT / "custom_components/hafo/translations/en.json").read_text())


def test_every_error_has_a_message() -> None:
    """An error is shown in words."""
    assert {*Fault, *Reason} == set(ENGLISH["exceptions"])


def test_every_type_of_forecast_is_described() -> None:
    """The menu names and explains each one."""
    menu = ENGLISH["config"]["step"]["user"]
    assert set(menu["menu_options"]) == set(menu["menu_option_descriptions"]) == set(FIELDS)


def test_the_form_elements_use_the_same_words() -> None:
    """The elements carry their own copy of their strings, for when translations haven't loaded."""
    strings = json.loads((ROOT / "frontend/hafo-selectors/strings.json").read_text())
    assert ENGLISH["selector"] == strings
