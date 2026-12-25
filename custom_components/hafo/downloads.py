"""Download the files that forecasters need."""

import asyncio
import hashlib
from http import HTTPStatus
import logging
from pathlib import Path
from urllib.parse import urlsplit

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN
from .errors import ForecastError, Reason
from .forecasters import Download

_LOGGER = logging.getLogger(__name__)

# How long to wait for a download before saying that it isn't there yet. Home Assistant's start waits for this too.
WAIT_SECONDS = 5
# The whole download can take long, but not a single part of it
_TIMEOUT = aiohttp.ClientTimeout(total=None, connect=30, sock_read=60)
_PART_BYTES = 1024 * 1024
_TASKS: HassKey[dict[Download, asyncio.Task[None]]] = HassKey(f"{DOMAIN}_downloads")


def download_folder(hass: HomeAssistant) -> Path:
    """Return where downloads are kept, which recent versions of Home Assistant leave out of backups."""
    return Path(hass.config.path(".cache", DOMAIN))


async def async_ensure_download(hass: HomeAssistant, download: Download) -> None:
    """Return once a file is there, or say why it isn't.

    A download that takes long carries on in the background. Everyone who
    needs the file shares it, and is told that it isn't there yet.
    """
    path, host = download_folder(hass) / download.name, urlsplit(download.url).netloc
    tasks = hass.data.setdefault(_TASKS, {})
    if await hass.async_add_executor_job(path.exists):
        tasks.pop(download, None)
        return
    if (task := tasks.get(download)) is None:
        task = hass.async_create_background_task(_async_download(hass, download, path), f"{DOMAIN}_download")
        tasks[download] = task
    await asyncio.wait({task}, timeout=WAIT_SECONDS)
    if not task.done():
        raise ForecastError(Reason.DOWNLOADING, host=host)
    # Whoever asks after a failure starts over
    if tasks.get(download) is task:
        del tasks[download]
    try:
        await task
    except (aiohttp.ClientError, TimeoutError, OSError, ValueError) as error:
        raise ForecastError(Reason.DOWNLOAD_FAILED, host=host, error=str(error) or type(error).__name__) from error


async def async_remove_download(hass: HomeAssistant, download: Download) -> None:
    """Delete a file, and stop downloading it."""
    if (task := hass.data.get(_TASKS, {}).pop(download, None)) is not None:
        task.cancel()
        await asyncio.wait({task})
    path = download_folder(hass) / download.name
    await hass.async_add_executor_job(lambda: path.unlink(missing_ok=True))


async def _async_download(hass: HomeAssistant, download: Download, path: Path) -> None:
    _LOGGER.info("Downloading %s", download.url)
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
        async with async_get_clientsession(hass).get(download.url, timeout=_TIMEOUT) as response:
            if response.status != HTTPStatus.OK:
                msg = f"the server answered with status {response.status}"
                raise ValueError(msg)
            async for part in response.content.iter_chunked(_PART_BYTES):
                await hass.async_add_executor_job(append, part)
        if digest.hexdigest() != download.sha256:
            msg = "the file is damaged"
            raise ValueError(msg)
        await hass.async_add_executor_job(partial.replace, path)
    finally:
        await hass.async_add_executor_job(lambda: partial.unlink(missing_ok=True))
