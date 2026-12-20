"""Tests for the atoll_streamer diagnostic audio stream sensors."""

from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.atoll_streamer.api import PlaybackState, PlayerState, PowerState
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import (
    ATTR_DEVICE_CLASS,
    ATTR_UNIT_OF_MEASUREMENT,
    STATE_UNKNOWN,
    EntityCategory,
    UnitOfDataRate,
    UnitOfFrequency,
    UnitOfInformation,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

AUDIO_CODEC_ENTITY_ID = "sensor.sda200_salon_audio_codec"
SAMPLE_RATE_ENTITY_ID = "sensor.sda200_salon_sample_rate"
BIT_DEPTH_ENTITY_ID = "sensor.sda200_salon_bit_depth"
BIT_RATE_ENTITY_ID = "sensor.sda200_salon_bit_rate"

ALL_SENSOR_ENTITY_IDS = (
    AUDIO_CODEC_ENTITY_ID,
    SAMPLE_RATE_ENTITY_ID,
    BIT_DEPTH_ENTITY_ID,
    BIT_RATE_ENTITY_ID,
)


async def test_stream_sensors_diagnostic_and_disabled_by_default(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    init_integration: MockConfigEntry,
) -> None:
    """All four stream sensors are registered as diagnostic and disabled by default."""
    for entity_id in ALL_SENSOR_ENTITY_IDS:
        entry = entity_registry.async_get(entity_id)
        assert entry is not None
        assert entry.entity_category is EntityCategory.DIAGNOSTIC
        assert entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION
        assert hass.states.get(entity_id) is None


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_stream_sensors_report_full_metadata(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """When playing a stream with full metadata, all four sensors report values and units."""
    mock_client.get_state.return_value = PlayerState(
        power=PowerState.ONLINE,
        playback=PlaybackState.PLAYING,
        volume=30,
        muted=False,
        codec="flac",
        sample_rate=96_000,
        bits_per_sample=24,
        bit_rate=2_822_400,
    )
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    codec_state = hass.states.get(AUDIO_CODEC_ENTITY_ID)
    assert codec_state is not None
    assert codec_state.state == "flac"
    assert ATTR_DEVICE_CLASS not in codec_state.attributes
    assert ATTR_UNIT_OF_MEASUREMENT not in codec_state.attributes

    sample_rate_state = hass.states.get(SAMPLE_RATE_ENTITY_ID)
    assert sample_rate_state is not None
    assert float(sample_rate_state.state) == pytest.approx(96.0)
    assert sample_rate_state.attributes[ATTR_DEVICE_CLASS] == SensorDeviceClass.FREQUENCY
    assert sample_rate_state.attributes[ATTR_UNIT_OF_MEASUREMENT] == UnitOfFrequency.KILOHERTZ

    bit_depth_state = hass.states.get(BIT_DEPTH_ENTITY_ID)
    assert bit_depth_state is not None
    assert bit_depth_state.state == "24"
    assert ATTR_DEVICE_CLASS not in bit_depth_state.attributes
    assert bit_depth_state.attributes[ATTR_UNIT_OF_MEASUREMENT] == UnitOfInformation.BITS

    bit_rate_state = hass.states.get(BIT_RATE_ENTITY_ID)
    assert bit_rate_state is not None
    assert float(bit_rate_state.state) == pytest.approx(2822.4)
    assert bit_rate_state.attributes[ATTR_DEVICE_CLASS] == SensorDeviceClass.DATA_RATE
    assert bit_rate_state.attributes[ATTR_UNIT_OF_MEASUREMENT] == UnitOfDataRate.KILOBITS_PER_SECOND


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_stream_sensors_partial_and_zero_metadata(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """Missing or zero stream metadata fields report unknown while present fields stay populated."""
    mock_client.get_state.return_value = PlayerState(
        power=PowerState.ONLINE,
        playback=PlaybackState.PLAYING,
        volume=25,
        muted=False,
        codec="audio/unknown",
        sample_rate=88_200,
        bits_per_sample=0,
        bit_rate=None,
    )
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    codec_state = hass.states.get(AUDIO_CODEC_ENTITY_ID)
    sample_rate_state = hass.states.get(SAMPLE_RATE_ENTITY_ID)
    bit_depth_state = hass.states.get(BIT_DEPTH_ENTITY_ID)
    bit_rate_state = hass.states.get(BIT_RATE_ENTITY_ID)

    assert codec_state is not None
    assert codec_state.state == "audio/unknown"
    assert sample_rate_state is not None
    assert float(sample_rate_state.state) == pytest.approx(88.2)
    assert bit_depth_state is not None
    assert bit_depth_state.state == STATE_UNKNOWN
    assert bit_rate_state is not None
    assert bit_rate_state.state == STATE_UNKNOWN


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
@pytest.mark.parametrize(
    ("power", "playback"),
    [
        (PowerState.NETWORK_STANDBY, PlaybackState.PLAYING),
        (PowerState.ONLINE, PlaybackState.STOPPED),
    ],
)
async def test_stream_sensors_unknown_when_standby_or_stopped(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client: AsyncMock,
    power: PowerState,
    playback: PlaybackState,
) -> None:
    """Sensors report unknown in standby or when stopped even if stale metadata is present."""
    mock_client.get_state.return_value = PlayerState(
        power=power,
        playback=playback,
        volume=25,
        muted=False,
        codec="flac",
        sample_rate=44_100,
        bits_per_sample=16,
        bit_rate=1_411_200,
    )
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    for entity_id in ALL_SENSOR_ENTITY_IDS:
        state = hass.states.get(entity_id)
        assert state is not None
        assert state.state == STATE_UNKNOWN


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_stream_sensors_report_metadata_when_paused(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """Sensors continue reporting active stream metadata while playback is paused."""
    mock_client.get_state.return_value = PlayerState(
        power=PowerState.ONLINE,
        playback=PlaybackState.PAUSED,
        volume=25,
        muted=False,
        codec="mp3",
        sample_rate=44_100,
        bits_per_sample=16,
        bit_rate=320_000,
    )
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    codec_state = hass.states.get(AUDIO_CODEC_ENTITY_ID)
    bit_rate_state = hass.states.get(BIT_RATE_ENTITY_ID)
    assert codec_state is not None
    assert codec_state.state == "mp3"
    assert bit_rate_state is not None
    assert float(bit_rate_state.state) == pytest.approx(320.0)
