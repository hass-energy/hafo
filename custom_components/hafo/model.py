"""Fetch the file that Chronos-3 forecasts with."""

import asyncio
import hashlib
from http import HTTPStatus
import logging
from pathlib import Path

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN
from .errors import ForecastError, Reason

_LOGGER = logging.getLogger(__name__)

MODEL_URL = (
    "https://huggingface.co/amazon/chronos-3-mini/resolve/beab35ff4ac40b6a0c1c814cc2911c87af64cc2f/model.safetensors"
)
MODEL_SHA256 = "dc42c2b3f18cfac3838af76fc325a54a88ddf44b170268a80f719b133504ca4c"

# The whole download can take long, but not a single part of it
_TIMEOUT = aiohttp.ClientTimeout(total=None, connect=30, sock_read=60)
_PART_BYTES = 1024 * 1024
_DOWNLOAD: HassKey[asyncio.Task[None]] = HassKey(f"{DOMAIN}_model_download")


def model_path(hass: HomeAssistant) -> Path:
    """Return where the model is kept, which recent versions of Home Assistant leave out of backups."""
    return Path(hass.config.path(".cache", DOMAIN, f"chronos-3-mini-{MODEL_SHA256[:8]}.safetensors"))


async def async_ensure_model(hass: HomeAssistant) -> None:
    """Download the model unless it is there already.

    Everyone who needs it waits for the same download, which carries on when
    one of them gives up.
    """
    path = model_path(hass)
    if await hass.async_add_executor_job(path.exists):
        return
    task = hass.data.get(_DOWNLOAD)
    if task is None or task.done():
        task = hass.async_create_background_task(_async_download(hass, path), f"{DOMAIN}_model_download")
        hass.data[_DOWNLOAD] = task
    try:
        await asyncio.shield(task)
    except (aiohttp.ClientError, TimeoutError, OSError, ValueError) as error:
        raise ForecastError(Reason.DOWNLOAD_FAILED, error=str(error) or type(error).__name__) from error


async def _async_download(hass: HomeAssistant, path: Path) -> None:
    _LOGGER.info("Downloading Chronos-3 from %s", MODEL_URL)
    partial = path.with_suffix(".partial")
    digest = hashlib.sha256()

    def begin() -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        partial.write_bytes(b"")

    def append(part: bytes) -> None:
        with partial.open("ab") as file:
            file.write(part)
        digest.update(part)

    await hass.async_add_executor_job(begin)
    try:
        async with async_get_clientsession(hass).get(MODEL_URL, timeout=_TIMEOUT) as response:
            if response.status != HTTPStatus.OK:
                msg = f"the server answered with status {response.status}"
                raise ValueError(msg)
            async for part in response.content.iter_chunked(_PART_BYTES):
                await hass.async_add_executor_job(append, part)
        if digest.hexdigest() != MODEL_SHA256:
            msg = "the file is damaged"
            raise ValueError(msg)
        await hass.async_add_executor_job(partial.replace, path)
    finally:
        await hass.async_add_executor_job(lambda: partial.unlink(missing_ok=True))
