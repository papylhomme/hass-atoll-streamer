"""Per-input enable/disable switch entity for atoll_streamer."""

import re
from typing import TYPE_CHECKING, Any

from custom_components.atoll_streamer.entity import AtollStreamerEntity
from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory

if TYPE_CHECKING:
    from custom_components.atoll_streamer.coordinator import AtollStreamerDataUpdateCoordinator

_SPECIAL_LABELS: dict[str, str] = {
    "usb": "USB",
    "aes": "AES",
    "spdif": "S/PDIF",
    "hdmi": "HDMI",
    "aux": "AUX",
}


def format_input_label(entry_id: str) -> str:
    """Format a StreamSDK menu entry ID (e.g. ``optical1``) into a readable input label."""
    lowered = entry_id.lower()
    if lowered in _SPECIAL_LABELS:
        return _SPECIAL_LABELS[lowered]
    spaced = re.sub(r"([a-zA-Z])(\d+)$", r"\1 \2", entry_id).replace("_", " ")
    parts = spaced.split()
    return " ".join(_SPECIAL_LABELS.get(part.lower(), part.capitalize()) for part in parts)


class AtollStreamerInputEnabledSwitch(SwitchEntity, AtollStreamerEntity):
    """Switch entity enabling or disabling one physical input in the streamer menu."""

    def __init__(
        self,
        coordinator: AtollStreamerDataUpdateCoordinator,
        entry_id: str,
    ) -> None:
        """Initialize the switch for one physical input key."""
        self._entry_id = entry_id
        self._input_label = format_input_label(entry_id)
        self._attr_translation_placeholders = {"input": self._input_label}
        description = SwitchEntityDescription(
            key=f"input_enabled_{entry_id}",
            translation_key="input_enabled",
            entity_category=EntityCategory.CONFIG,
            entity_registry_enabled_default=False,
        )
        super().__init__(coordinator, description)

    @property
    def is_on(self) -> bool | None:
        """Return whether this physical input is enabled."""
        return self.coordinator.data.settings.menu_entries.get(self._entry_id)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable this physical input on the streamer."""
        await self._async_set_enabled(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable this physical input on the streamer."""
        await self._async_set_enabled(False)

    async def _async_set_enabled(self, enabled: bool) -> None:
        """Write the enabled state, invalidate cached inputs/menu entries, and refresh."""
        await self._async_write(
            lambda client: client.set_menu_entry_enabled(self._entry_id, enabled),
            "input_enabled_set_failed",
            refresh=False,
            input=self._input_label,
        )
        self.coordinator.invalidate_inputs_and_menu_entries()
        await self.coordinator.async_refresh()
