"""Diagnostic audio stream sensor entity descriptions for atoll_streamer."""

from typing import TYPE_CHECKING

from custom_components.atoll_streamer.api import PlaybackState
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory, UnitOfDataRate, UnitOfFrequency, UnitOfInformation

from .entity import AtollStreamerSensorEntityDescription

if TYPE_CHECKING:
    from custom_components.atoll_streamer.api import PlayerState
    from custom_components.atoll_streamer.coordinator import AtollStreamerCoordinatorData


def _active_state(data: AtollStreamerCoordinatorData) -> PlayerState | None:
    """Return the player state when the streamer is online and not stopped."""
    state = data.state
    if not state.is_on or state.playback is PlaybackState.STOPPED:
        return None
    return state


def _positive_int(value: int | None) -> int | None:
    """Return value when it is a positive integer, otherwise None."""
    return value if value is not None and value > 0 else None


ENTITY_DESCRIPTIONS: tuple[AtollStreamerSensorEntityDescription, ...] = (
    AtollStreamerSensorEntityDescription(
        key="audio_codec",
        translation_key="audio_codec",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda data: (state.codec or None) if (state := _active_state(data)) else None,
    ),
    AtollStreamerSensorEntityDescription(
        key="sample_rate",
        translation_key="sample_rate",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        device_class=SensorDeviceClass.FREQUENCY,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        suggested_unit_of_measurement=UnitOfFrequency.KILOHERTZ,
        suggested_display_precision=1,
        value_fn=lambda data: _positive_int(state.sample_rate) if (state := _active_state(data)) else None,
    ),
    AtollStreamerSensorEntityDescription(
        key="bit_depth",
        translation_key="bit_depth",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        native_unit_of_measurement=UnitOfInformation.BITS,
        suggested_display_precision=0,
        value_fn=lambda data: _positive_int(state.bits_per_sample) if (state := _active_state(data)) else None,
    ),
    AtollStreamerSensorEntityDescription(
        key="bit_rate",
        translation_key="bit_rate",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        device_class=SensorDeviceClass.DATA_RATE,
        native_unit_of_measurement=UnitOfDataRate.BITS_PER_SECOND,
        suggested_unit_of_measurement=UnitOfDataRate.KILOBITS_PER_SECOND,
        suggested_display_precision=0,
        value_fn=lambda data: _positive_int(state.bit_rate) if (state := _active_state(data)) else None,
    ),
)
