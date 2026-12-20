"""
Custom integration to integrate atoll_streamer with Home Assistant.

For more details about this integration, please refer to:
https://github.com/papylhomme/hass-atoll-streamer
"""

from typing import TYPE_CHECKING

from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import homeassistant.helpers.config_validation as cv
from homeassistant.loader import async_get_loaded_integration

from .api import AtollClient, AtollError
from .const import DOMAIN
from .coordinator import AtollStreamerDataUpdateCoordinator
from .data import AtollStreamerData

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import AtollStreamerConfigEntry

PLATFORMS: list[Platform] = [Platform.MEDIA_PLAYER, Platform.NUMBER, Platform.SENSOR, Platform.SWITCH]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AtollStreamerConfigEntry,
) -> None:
    """Set up a config entry: read the device identity, fetch the first state, then forward every platform."""
    client = AtollClient(
        entry.data[CONF_HOST],
        entry.data[CONF_PORT],
        session=async_get_clientsession(hass),
    )

    try:
        device_info = await client.get_device_info()
    except AtollError as exception:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="update_failed",
        ) from exception

    coordinator = AtollStreamerDataUpdateCoordinator(hass, entry)

    entry.runtime_data = AtollStreamerData(
        client=client,
        integration=async_get_loaded_integration(hass, entry.domain),
        coordinator=coordinator,
        device_info=device_info,
    )

    await coordinator.async_config_entry_first_refresh()

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)


async def async_unload_entry(
    hass: HomeAssistant,
    entry: AtollStreamerConfigEntry,
) -> None:
    """Unload a config entry."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)
