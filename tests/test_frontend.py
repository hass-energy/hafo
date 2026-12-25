"""Tests for the form's own elements."""

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL, UrlManager
from homeassistant.components.frontend import DOMAIN as FRONTEND_DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.hafo.frontend import BUNDLE, EquationsSelector, async_register_frontend, bundle_url


async def test_the_bundle_is_served(hass: HomeAssistant, hass_client: ClientSessionGenerator) -> None:
    """Every page loads the elements, which the form and every forecast register."""
    assert await async_setup_component(hass, "http", {})
    hass.data[DATA_EXTRA_MODULE_URL] = UrlManager(lambda _change, _url: None, [])
    hass.config.components.add(FRONTEND_DOMAIN)
    await async_register_frontend(hass)
    await async_register_frontend(hass)
    await hass.async_block_till_done()
    assert hass.data[DATA_EXTRA_MODULE_URL].urls == {bundle_url(BUNDLE)}
    client = await hass_client()
    response = await client.get(bundle_url(BUNDLE))
    assert response.status == 200
    assert EquationsSelector.selector_type in await response.text()
