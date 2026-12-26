"""Form fields shown by hafo's own elements, and the bundle that defines them.

Home Assistant shows a selector of type ``X`` with the element
``ha-selector-X``, which the bundle registers.
"""

from collections.abc import Iterable
import hashlib
from pathlib import Path
from typing import TypedDict

from homeassistant.components import websocket_api
from homeassistant.components.frontend import DOMAIN as FRONTEND_DOMAIN
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.helpers.selector import Selector
from homeassistant.setup import async_when_setup
from homeassistant.util.hass_dict import HassKey
import voluptuous as vol

from .const import DOMAIN
from .preview import websocket_preview_input
from .settings import Input

BUNDLE = Path(__file__).parent / "www" / "hafo-selectors.min.js"

_REGISTERED: HassKey[bool] = HassKey(f"{DOMAIN}_frontend_registered")


class EquationsSelectorConfig(TypedDict):
    """What the element offers: entities from ``domains``."""

    domains: list[str]


class EquationsSelector(Selector[EquationsSelectorConfig]):
    """Write a list of equations of entities, the simplest of which is an entity on its own."""

    selector_type = "hafo_equations"

    CONFIG_SCHEMA = vol.Schema({vol.Required("domains"): [str]})

    def __call__(self, data: object) -> list[str]:
        """Return the submitted equations, which can still be wrong, without blank or repeated ones."""
        return _without_blanks(vol.Schema([str])(data))


class InputsSelectorConfig(EquationsSelectorConfig):
    """What the element offers, and the attributes that an entity has a forecast in."""

    forecast_attributes: list[str]


class InputsSelector(Selector[InputsSelectorConfig]):
    """Write a list of inputs, each a list of equations for the same thing."""

    selector_type = "hafo_inputs"

    CONFIG_SCHEMA = vol.Schema({vol.Required("domains"): [str], vol.Required("forecast_attributes"): [str]})

    def __call__(self, data: object) -> list[Input]:
        """Return the submitted inputs, which can still be wrong, without blank or repeated equations."""
        submitted: list[list[str]] = vol.Schema([[str]])(data)
        return [equations for item in submitted if (equations := _without_blanks(item))]


def _without_blanks(equations: Iterable[str]) -> list[str]:
    """Return equations without blank or repeated ones."""
    return [equation for equation in dict.fromkeys(item.strip() for item in equations) if equation]


def bundle_url(bundle: Path) -> str:
    """Return the URL a bundle is served from, which changes with its content so browsers can keep it."""
    return f"/{DOMAIN}_static/{hashlib.sha256(bundle.read_bytes()).hexdigest()[:12]}/{bundle.name}"


async def async_register_frontend(hass: HomeAssistant) -> bool:
    """Load hafo's form elements into the frontend, and return whether open pages have to be reloaded for them.

    The setup form calls this as well as a forecast does, as the first
    forecast's form is shown before any forecast has been set up.
    """
    if hass.data.get(_REGISTERED):
        return False
    hass.data[_REGISTERED] = True
    websocket_api.async_register_command(hass, websocket_preview_input)

    # Home Assistant can run without a web server, as it does in tests
    http = getattr(hass, "http", None)
    if http is None:
        return False
    url = await hass.async_add_executor_job(bundle_url, BUNDLE)
    await http.async_register_static_paths([StaticPathConfig(url, str(BUNDLE), cache_headers=True)])

    async def add_bundle(hass: HomeAssistant, _component: str) -> None:
        add_extra_js_url(hass, url)

    async_when_setup(hass, FRONTEND_DOMAIN, add_bundle)
    return True
