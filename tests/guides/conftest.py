"""Let the guides run a Home Assistant of their own, with a web server for a browser."""

from collections.abc import Generator
from datetime import UTC

from homeassistant.util import dt as dt_util
import pytest
from pytest_socket import enable_socket

from tools.guides.runner import fetch_downloads


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup() -> None:
    """Download what the guides need, before the plugin for testing Home Assistant blocks other computers."""
    fetch_downloads()


@pytest.fixture(autouse=True)
def allow_connections() -> None:
    """Allow what the plugin for testing Home Assistant blocks."""
    enable_socket()


@pytest.fixture(autouse=True)
def restore_time_zone() -> Generator[None]:
    """Put back the time zone that the plugin expects at the end of a test."""
    yield
    dt_util.set_default_time_zone(UTC)
