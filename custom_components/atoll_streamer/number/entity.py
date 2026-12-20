"""Number entity base class and description for atoll_streamer."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from custom_components.atoll_streamer.entity import AtollStreamerEntity
from homeassistant.components.number import NumberEntity, NumberEntityDescription

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from custom_components.atoll_streamer.api import AtollClient
    from custom_components.atoll_streamer.coordinator import AtollStreamerCoordinatorData


@dataclass(frozen=True, kw_only=True)
class AtollStreamerNumberEntityDescription(NumberEntityDescription, frozen_or_thawed=True):
    """Describe one hardware number setting on an ATOLL streamer."""

    value_fn: Callable[[AtollStreamerCoordinatorData], int | None]
    set_fn: Callable[[AtollClient, int], Awaitable[None]]
    error_translation_key: str


class AtollStreamerNumber(NumberEntity, AtollStreamerEntity):
    """Number entity backed by an ATOLL hardware setting."""

    entity_description: AtollStreamerNumberEntityDescription

    @property
    def native_value(self) -> float | None:
        """Return the current setting value."""
        return self.entity_description.value_fn(self.coordinator.data)

    async def async_set_native_value(self, value: float) -> None:
        """Write the setting value to the device and refresh."""
        rounded = round(value)
        await self._async_write(
            lambda client: self.entity_description.set_fn(client, rounded),
            self.entity_description.error_translation_key,
        )
