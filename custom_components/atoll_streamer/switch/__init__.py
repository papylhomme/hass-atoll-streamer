"""Switch platform for atoll_streamer."""

from typing import TYPE_CHECKING

from .input_enabled import AtollStreamerInputEnabledSwitch
from .softvol import ENTITY_DESCRIPTIONS as SOFTVOL_DESCRIPTIONS, AtollStreamerSoftvolSwitch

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
    """Set up the switch platform for hardware toggles exposed by the device."""
    coordinator = entry.runtime_data.coordinator
    settings = coordinator.data.settings
    entities: list[AtollStreamerSoftvolSwitch | AtollStreamerInputEnabledSwitch] = []

    if settings.softvol is not None:
        entities.extend(AtollStreamerSoftvolSwitch(coordinator, description) for description in SOFTVOL_DESCRIPTIONS)

    entities.extend(
        AtollStreamerInputEnabledSwitch(coordinator, entry_id) for entry_id in sorted(settings.menu_entries)
    )

    if entities:
        async_add_entities(entities)
