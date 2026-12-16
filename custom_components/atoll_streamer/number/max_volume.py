"""Hardware maximum volume limit entity for atoll_streamer."""

from custom_components.atoll_streamer.entity import AtollStreamerEntity
from homeassistant.components.number import NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.const import EntityCategory

ENTITY_DESCRIPTIONS: tuple[NumberEntityDescription, ...] = (
    NumberEntityDescription(
        key="max_volume",
        translation_key="max_volume",
        entity_category=EntityCategory.CONFIG,
        native_min_value=0,
        native_max_value=100,
        native_step=1,
        mode=NumberMode.BOX,
    ),
)


class AtollStreamerMaxVolumeNumber(NumberEntity, AtollStreamerEntity):
    """Number entity for the device's hardware maximum volume limit."""

    @property
    def native_value(self) -> float | None:
        """Return the current hardware volume limit."""
        return self.coordinator.data.max_volume

    async def async_set_native_value(self, value: float) -> None:
        """Write the hardware volume limit to the device and refresh."""
        await self._async_write(lambda client: client.set_max_volume(round(value)), "max_volume_set_failed")
