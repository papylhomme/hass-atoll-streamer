"""Hardware configuration number entity descriptions for atoll_streamer."""

from homeassistant.components.number import NumberMode
from homeassistant.const import EntityCategory

from .entity import AtollStreamerNumberEntityDescription

ENTITY_DESCRIPTIONS: tuple[AtollStreamerNumberEntityDescription, ...] = (
    AtollStreamerNumberEntityDescription(
        key="max_volume",
        translation_key="max_volume",
        entity_category=EntityCategory.CONFIG,
        native_min_value=0,
        native_max_value=100,
        native_step=1,
        mode=NumberMode.BOX,
        value_fn=lambda data: data.settings.max_volume,
        set_fn=lambda client, value: client.set_max_volume(value),
        error_translation_key="max_volume_set_failed",
    ),
    AtollStreamerNumberEntityDescription(
        key="audio_balance",
        translation_key="audio_balance",
        entity_category=EntityCategory.CONFIG,
        native_min_value=-9,
        native_max_value=9,
        native_step=1,
        mode=NumberMode.SLIDER,
        value_fn=lambda data: data.settings.audio_balance,
        set_fn=lambda client, value: client.set_audio_balance(value),
        error_translation_key="audio_balance_set_failed",
    ),
)
