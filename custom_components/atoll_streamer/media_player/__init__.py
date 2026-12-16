"""Media player platform for atoll_streamer."""

from typing import TYPE_CHECKING

from .player import ENTITY_DESCRIPTIONS, AtollStreamerMediaPlayer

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
    """Set up the media player platform."""
    async_add_entities(
        AtollStreamerMediaPlayer(entry.runtime_data.coordinator, description) for description in ENTITY_DESCRIPTIONS
    )
