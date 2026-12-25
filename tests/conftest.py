"""Test configuration and fixtures for HAFO."""

from collections.abc import AsyncGenerator
from logging import config as logging_config_module

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.recorder.core import Recorder
from homeassistant.core import HomeAssistant
import pytest

from .recorder import NOW

# Enable custom component for testing
pytest_plugins = ["pytest_homeassistant_custom_component"]


@pytest.fixture(autouse=True, scope="session")
def configure_logging() -> None:
    """Configure logging to suppress verbose Home Assistant DEBUG messages during tests."""
    logging_config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "brief": {"format": "%(levelname)s: %(name)s: %(message)s"},
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "brief",
                "stream": "ext://sys.stdout",
            },
        },
        "loggers": {
            # Suppress verbose DEBUG logs from Home Assistant core
            "homeassistant.core": {
                "level": "WARNING",
                "handlers": ["console"],
                "propagate": False,
            },
            # Keep our custom component logs at INFO level for debugging
            "custom_components.hafo": {
                "level": "INFO",
                "handlers": ["console"],
                "propagate": False,
            },
        },
        "root": {
            "level": "WARNING",
            "handlers": ["console"],
        },
    }
    logging_config_module.dictConfig(logging_config)


@pytest.fixture
async def recorded_hass(
    recorder_mock: Recorder, enable_custom_integrations: None, hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> AsyncGenerator[HomeAssistant]:
    """Provide Home Assistant with a recorder, at a fixed time."""
    freezer.move_to(NOW)
    yield hass
    # A query that is still running when the recorder closes its database crashes Python
    await hass.async_block_till_done(wait_background_tasks=True)
