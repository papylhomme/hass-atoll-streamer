"""
Runtime data types for atoll_streamer.

Access pattern: entry.runtime_data.client / entry.runtime_data.coordinator
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.loader import Integration

    from .api import AtollClient, DeviceInfo
    from .coordinator import AtollStreamerDataUpdateCoordinator


type AtollStreamerConfigEntry = ConfigEntry[AtollStreamerData]


@dataclass
class AtollStreamerData:
    """Runtime data stored on the config entry after a successful setup."""

    client: AtollClient
    coordinator: AtollStreamerDataUpdateCoordinator
    integration: Integration
    device_info: DeviceInfo
