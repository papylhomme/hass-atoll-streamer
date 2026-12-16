"""Number platform for atoll_streamer."""

from typing import TYPE_CHECKING

from .max_volume import ENTITY_DESCRIPTIONS, AtollStreamerMaxVolumeNumber

# Acts on the device: the coordinator does not limit outbound calls.
PARALLEL_UPDATES = 1

if TYPE_CHECKING:
    from custom_components.atoll_streamer.data import AtollStreamerConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AtollStreamerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the number platform when the device exposes a hardware volume limit."""
    coordinator = entry.runtime_data.coordinator
    if coordinator.data.max_volume is None:
        return
    async_add_entities(AtollStreamerMaxVolumeNumber(coordinator, description) for description in ENTITY_DESCRIPTIONS)
