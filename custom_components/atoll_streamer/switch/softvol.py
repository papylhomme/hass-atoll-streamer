"""Digital output volume (softvol) switch entity for atoll_streamer."""

from typing import Any

from custom_components.atoll_streamer.entity import AtollStreamerEntity
from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory

ENTITY_DESCRIPTIONS: tuple[SwitchEntityDescription, ...] = (
    SwitchEntityDescription(
        key="softvol",
        translation_key="softvol",
        entity_category=EntityCategory.CONFIG,
    ),
)


class AtollStreamerSoftvolSwitch(SwitchEntity, AtollStreamerEntity):
    """Switch entity for digital output volume control (``settings:/atoll/softvol``)."""

    @property
    def is_on(self) -> bool | None:
        """Return whether digital output volume control is enabled."""
        return self.coordinator.data.settings.softvol

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable digital output volume control."""
        await self._async_write(lambda client: client.set_softvol(True), "softvol_set_failed")

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable digital output volume control (fixed digital output)."""
        await self._async_write(lambda client: client.set_softvol(False), "softvol_set_failed")
