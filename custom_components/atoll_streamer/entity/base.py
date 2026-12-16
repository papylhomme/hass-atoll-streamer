"""Base entity class for atoll_streamer."""

from typing import TYPE_CHECKING, Any

from custom_components.atoll_streamer.api import AtollError
from custom_components.atoll_streamer.const import ATTRIBUTION, DOMAIN, MANUFACTURER
from custom_components.atoll_streamer.coordinator import AtollStreamerDataUpdateCoordinator
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo, format_mac
from homeassistant.helpers.update_coordinator import CoordinatorEntity

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from custom_components.atoll_streamer.api import AtollClient
    from homeassistant.helpers.entity import EntityDescription


class AtollStreamerEntity(CoordinatorEntity[AtollStreamerDataUpdateCoordinator]):
    """Base entity providing device info, unique ID and attribution."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: AtollStreamerDataUpdateCoordinator,
        entity_description: EntityDescription,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.entity_description = entity_description
        info = coordinator.config_entry.runtime_data.device_info
        self._attr_unique_id = f"{info.serial_number}_{entity_description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, info.serial_number)},
            connections={(CONNECTION_NETWORK_MAC, format_mac(info.mac_address))} if info.mac_address else set(),
            name=info.name or coordinator.config_entry.title,
            manufacturer=info.manufacturer or MANUFACTURER,
            model=info.model or None,
            serial_number=info.serial_number,
            sw_version=info.firmware or None,
        )

    async def _async_write(
        self,
        call: Callable[[AtollClient], Awaitable[Any]],
        translation_key: str,
        *,
        refresh: bool = True,
        **placeholders: str,
    ) -> None:
        """
        Run a write against the device, then optionally refresh the coordinator.

        Args:
            call: Receives the API client and performs the write.
            translation_key: Key of the exception message used when the write fails.
            refresh: Refresh the coordinator immediately once the write succeeds.
            **placeholders: Values for that message's placeholders.

        Raises:
            HomeAssistantError: If the device cannot be reached or rejects the write.

        """
        try:
            await call(self.coordinator.config_entry.runtime_data.client)
        except AtollError as exception:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key=translation_key,
                translation_placeholders=placeholders or None,
            ) from exception

        if refresh:
            await self.coordinator.async_refresh()
