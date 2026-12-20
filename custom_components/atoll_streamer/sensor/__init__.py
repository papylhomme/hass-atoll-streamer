"""Sensor platform for atoll_streamer."""

from typing import TYPE_CHECKING

from .diagnostic import ENTITY_DESCRIPTIONS
from .entity import AtollStreamerSensor

# Read-only entities backed by the coordinator.
PARALLEL_UPDATES = 0

if TYPE_CHECKING:
    from custom_components.atoll_streamer.data import AtollStreamerConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback


async def async_setup_entry(
    hass: HomeAssistant,
    entry: AtollStreamerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the diagnostic audio stream sensors."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(AtollStreamerSensor(coordinator, description) for description in ENTITY_DESCRIPTIONS)
