"""Tests for the form's own elements."""

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL, UrlManager
from homeassistant.components.frontend import DOMAIN as FRONTEND_DOMAIN
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.typing import ClientSessionGenerator

from custom_components.hafo.const import DOMAIN
from custom_components.hafo.frontend import BUNDLE, EquationsSelector, async_register_frontend, bundle_url


@pytest.fixture
async def frontend(hass: HomeAssistant) -> None:
    """Provide a web server, and what the frontend keeps of the scripts to load."""
    assert await async_setup_component(hass, "http", {})
    hass.data[DATA_EXTRA_MODULE_URL] = UrlManager(lambda _change, _url: None, [])
    hass.config.components.add(FRONTEND_DOMAIN)


@pytest.mark.usefixtures("recorder_mock", "enable_custom_integrations", "frontend")
async def test_the_first_form_asks_for_a_reload(hass: HomeAssistant) -> None:
    """A page that was open before the elements were there can't show them."""
    first = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert (first.get("type"), first.get("reason")) == (FlowResultType.ABORT, "reload_page")
    second = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert second.get("type") is FlowResultType.MENU


@pytest.mark.usefixtures("frontend")
async def test_the_bundle_is_served(hass: HomeAssistant, hass_client: ClientSessionGenerator) -> None:
    """Every page loads the elements, which the form and every forecast register."""
    assert await async_register_frontend(hass)
    assert not await async_register_frontend(hass)
    await hass.async_block_till_done()
    assert hass.data[DATA_EXTRA_MODULE_URL].urls == {bundle_url(BUNDLE)}
    client = await hass_client()
    response = await client.get(bundle_url(BUNDLE))
    assert response.status == 200
    assert EquationsSelector.selector_type in await response.text()
