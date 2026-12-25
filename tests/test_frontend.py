"""Tests for the form's own elements."""

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.hafo.frontend import BUNDLE, EquationsSelector, async_register_frontend, bundle_url


async def test_the_bundle_is_served(hass: HomeAssistant, hass_client: ClientSessionGenerator) -> None:
    """Browsers can load the elements, which the form and every forecast register."""
    assert await async_setup_component(hass, "http", {})
    await async_register_frontend(hass)
    await async_register_frontend(hass)
    client = await hass_client()
    response = await client.get(bundle_url(BUNDLE))
    assert response.status == 200
    assert EquationsSelector.selector_type in await response.text()
