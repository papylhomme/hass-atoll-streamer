"""Number platform for atoll_streamer."""

from typing import TYPE_CHECKING

from .configuration import ENTITY_DESCRIPTIONS
from .entity import AtollStreamerNumber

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
    """Set up the number platform for each hardware setting the device exposes."""
    coordinator = entry.runtime_data.coordinator
    entities = [
        AtollStreamerNumber(coordinator, description)
        for description in ENTITY_DESCRIPTIONS
        if description.value_fn(coordinator.data) is not None
    ]
    if entities:
        async_add_entities(entities)
