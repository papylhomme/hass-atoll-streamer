"""Tests for the atoll_streamer media_player entity."""

from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.atoll_streamer.api import AtollApiError, PlaybackState, PlayerState, PowerState
from homeassistant.components.media_player import (
    ATTR_INPUT_SOURCE,
    ATTR_INPUT_SOURCE_LIST,
    ATTR_MEDIA_DURATION,
    ATTR_MEDIA_POSITION,
    ATTR_MEDIA_TITLE,
    ATTR_MEDIA_VOLUME_LEVEL,
    ATTR_MEDIA_VOLUME_MUTED,
    DOMAIN as MEDIA_PLAYER_DOMAIN,
    SERVICE_SELECT_SOURCE,
    MediaPlayerState,
)
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_MEDIA_NEXT_TRACK,
    SERVICE_MEDIA_PAUSE,
    SERVICE_MEDIA_PLAY,
    SERVICE_MEDIA_PREVIOUS_TRACK,
    SERVICE_MEDIA_STOP,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    SERVICE_VOLUME_MUTE,
    SERVICE_VOLUME_SET,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

ENTITY_ID = "media_player.sda200_salon"


async def test_media_player_state_and_attributes(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """The entity exposes state, volume, mute, source and metadata from the coordinator."""
    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.state == MediaPlayerState.PLAYING
    assert state.attributes[ATTR_MEDIA_VOLUME_LEVEL] == pytest.approx(0.25)
    assert state.attributes[ATTR_MEDIA_VOLUME_MUTED] is False
    assert state.attributes[ATTR_INPUT_SOURCE] == "Optical 1"
    assert state.attributes[ATTR_INPUT_SOURCE_LIST] == ["Optical 1", "Coaxial 1"]
    assert state.attributes[ATTR_MEDIA_TITLE] == "Optical 1"
    assert state.attributes[ATTR_MEDIA_DURATION] == 240
    assert state.attributes[ATTR_MEDIA_POSITION] == 60


async def test_media_player_standby_is_off(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """Network standby reports MediaPlayerState.OFF and clears the active source."""
    mock_client.get_state.return_value = PlayerState(
        power=PowerState.NETWORK_STANDBY,
        playback=PlaybackState.STOPPED,
        volume=25,
        muted=False,
    )
    await init_integration.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()

    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.state == MediaPlayerState.OFF
    assert ATTR_INPUT_SOURCE not in state.attributes


async def test_media_player_controls(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """Service calls forward to the corresponding AtollClient methods."""
    await hass.services.async_call(MEDIA_PLAYER_DOMAIN, SERVICE_TURN_OFF, {ATTR_ENTITY_ID: ENTITY_ID}, blocking=True)
    mock_client.power_off.assert_awaited_once()
    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.state == MediaPlayerState.OFF

    await hass.services.async_call(MEDIA_PLAYER_DOMAIN, SERVICE_TURN_ON, {ATTR_ENTITY_ID: ENTITY_ID}, blocking=True)
    mock_client.power_on.assert_awaited_once_with()

    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN,
        SERVICE_VOLUME_SET,
        {ATTR_ENTITY_ID: ENTITY_ID, ATTR_MEDIA_VOLUME_LEVEL: 0.42},
        blocking=True,
    )
    mock_client.set_volume.assert_awaited_once_with(42)

    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN,
        SERVICE_VOLUME_MUTE,
        {ATTR_ENTITY_ID: ENTITY_ID, ATTR_MEDIA_VOLUME_MUTED: True},
        blocking=True,
    )
    mock_client.set_mute.assert_awaited_once_with(True)

    await hass.services.async_call(MEDIA_PLAYER_DOMAIN, SERVICE_MEDIA_PAUSE, {ATTR_ENTITY_ID: ENTITY_ID}, blocking=True)
    mock_client.pause.assert_awaited_once()

    await hass.services.async_call(MEDIA_PLAYER_DOMAIN, SERVICE_MEDIA_PLAY, {ATTR_ENTITY_ID: ENTITY_ID}, blocking=True)
    mock_client.resume.assert_awaited_once()

    await hass.services.async_call(MEDIA_PLAYER_DOMAIN, SERVICE_MEDIA_STOP, {ATTR_ENTITY_ID: ENTITY_ID}, blocking=True)
    mock_client.stop.assert_awaited_once()

    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN, SERVICE_MEDIA_NEXT_TRACK, {ATTR_ENTITY_ID: ENTITY_ID}, blocking=True
    )
    mock_client.next_track.assert_awaited_once()

    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN, SERVICE_MEDIA_PREVIOUS_TRACK, {ATTR_ENTITY_ID: ENTITY_ID}, blocking=True
    )
    mock_client.previous_track.assert_awaited_once()

    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN,
        SERVICE_SELECT_SOURCE,
        {ATTR_ENTITY_ID: ENTITY_ID, ATTR_INPUT_SOURCE: "Coaxial 1"},
        blocking=True,
    )
    mock_client.play.assert_awaited_once_with(mock_client.get_inputs.return_value[1])


async def test_select_source_wakes_device_when_off(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """Selecting a source while in standby calls power_on with that input."""
    mock_client.get_state.return_value = PlayerState(
        power=PowerState.NETWORK_STANDBY,
        playback=PlaybackState.STOPPED,
        volume=25,
        muted=False,
    )
    await init_integration.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()

    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN,
        SERVICE_SELECT_SOURCE,
        {ATTR_ENTITY_ID: ENTITY_ID, ATTR_INPUT_SOURCE: "Optical 1"},
        blocking=True,
    )
    mock_client.power_on.assert_awaited_once_with(mock_client.get_inputs.return_value[0])


async def test_select_unknown_source_raises_validation_error(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """Selecting a non-existent input raises ServiceValidationError."""
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            MEDIA_PLAYER_DOMAIN,
            SERVICE_SELECT_SOURCE,
            {ATTR_ENTITY_ID: ENTITY_ID, ATTR_INPUT_SOURCE: "Phono"},
            blocking=True,
        )


async def test_command_failure_raises_home_assistant_error(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """An AtollError during a command is translated into HomeAssistantError."""
    mock_client.next_track.side_effect = AtollApiError("Control is not supported")

    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            MEDIA_PLAYER_DOMAIN, SERVICE_MEDIA_NEXT_TRACK, {ATTR_ENTITY_ID: ENTITY_ID}, blocking=True
        )
