"""Tests for the atoll_streamer media_player entity."""

from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.atoll_streamer.api import (
    AtollApiError,
    AtollConnectionError,
    BrowseNode,
    ItemKind,
    MediaItem,
    PlaybackState,
    PlayerState,
    PowerState,
)
from homeassistant.components.media_player import (
    ATTR_INPUT_SOURCE,
    ATTR_INPUT_SOURCE_LIST,
    ATTR_MEDIA_CONTENT_ID,
    ATTR_MEDIA_CONTENT_TYPE,
    ATTR_MEDIA_DURATION,
    ATTR_MEDIA_POSITION,
    ATTR_MEDIA_TITLE,
    ATTR_MEDIA_VOLUME_LEVEL,
    ATTR_MEDIA_VOLUME_MUTED,
    DATA_COMPONENT,
    DOMAIN as MEDIA_PLAYER_DOMAIN,
    SERVICE_PLAY_MEDIA,
    SERVICE_SELECT_SOURCE,
    BrowseError,
    MediaClass,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
)
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_SUPPORTED_FEATURES,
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


async def test_supported_features_include_browse_and_play(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """The media player advertises BROWSE_MEDIA and PLAY_MEDIA."""
    state = hass.states.get(ENTITY_ID)
    assert state is not None
    features = state.attributes[ATTR_SUPPORTED_FEATURES]
    assert features & MediaPlayerEntityFeature.BROWSE_MEDIA
    assert features & MediaPlayerEntityFeature.PLAY_MEDIA


async def test_browse_media_root_and_service_filtering(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """Browsing root and services maps containers/audio and drops non-media rows and skin icons."""
    entity = hass.data[DATA_COMPONENT].get_entity(ENTITY_ID)
    assert entity is not None

    mock_client.browse.return_value = BrowseNode(
        title="UI",
        path="ui:",
        children=(
            MediaItem(
                kind=ItemKind.CONTAINER,
                title="Radio Internet",
                path="ui:/airable_radios",
                icon="skin:iconAirable",
            ),
            MediaItem(
                kind=ItemKind.CONTAINER,
                title="Deezer",
                path="ui:/airable_deezer",
                icon="skin:iconDeezer",
            ),
        ),
        total=2,
    )

    root = await entity.async_browse_media()
    mock_client.browse.assert_awaited_once_with(None, start=0)
    assert root.title == "SDA200 Salon"
    assert root.media_class == MediaClass.MUSIC
    assert root.children is not None
    assert [child.title for child in root.children] == ["Radio Internet", "Deezer"]
    assert all(child.can_expand and not child.can_play for child in root.children)
    assert all(child.thumbnail is None for child in root.children)

    mock_client.browse.reset_mock()
    mock_client.browse.return_value = BrowseNode(
        title="Deezer",
        path="airable:https://example.invalid/deezer",
        children=(
            MediaItem(
                kind=ItemKind.AUDIO,
                title="Flow",
                path="airable:https://example.invalid/deezer/flow",
                icon="https://assets.example.invalid/flow.jpg",
                raw={
                    "type": "audio",
                    "audioType": "audioBroadcast",
                    "title": "Flow",
                    "path": "airable:https://example.invalid/deezer/flow",
                },
            ),
            MediaItem(
                kind=ItemKind.CONTAINER,
                title="Charts",
                path="airable:https://example.invalid/deezer/charts",
            ),
            MediaItem(
                kind=ItemKind.ACTION,
                title="Logout user@example.com",
                path="airable:logout:deezer:x",
            ),
        ),
        total=3,
    )

    deezer = await entity.async_browse_media(MediaType.MUSIC, "ui:/airable_deezer")
    mock_client.browse.assert_awaited_once_with("ui:/airable_deezer", start=0)
    assert deezer.title == "Deezer"
    assert deezer.children is not None
    assert [child.title for child in deezer.children] == ["Flow", "Charts"]
    flow, charts = deezer.children
    assert flow.can_play is True
    assert flow.can_expand is False
    assert flow.media_class == MediaClass.CHANNEL
    assert flow.media_content_type == MediaType.CHANNEL
    assert flow.thumbnail == "https://assets.example.invalid/flow.jpg"
    assert charts.can_expand is True
    assert charts.can_play is False
    assert charts.media_class == MediaClass.DIRECTORY


async def test_browse_media_tracks_and_pagination(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """Track items include artist in title, and paginated containers expose a Next page child."""
    entity = hass.data[DATA_COMPONENT].get_entity(ENTITY_ID)
    assert entity is not None

    track_path = "airable:https://example.invalid/track/1"
    charts_path = "airable:https://example.invalid/deezer/charts/tracks"
    mock_client.browse.return_value = BrowseNode(
        title="Top Tracks",
        path=charts_path,
        children=(
            MediaItem(
                kind=ItemKind.AUDIO,
                title="Loser",
                path=track_path,
                artist="Tame Impala",
                icon="http://cdn.example.invalid/cover.jpg",
                raw={"type": "audio", "title": "Loser", "path": track_path},
            ),
        ),
        total=120,
        next_start=50,
    )

    page1 = await entity.async_browse_media(MediaType.MUSIC, charts_path)
    assert page1.children is not None
    assert len(page1.children) == 2
    track, next_page = page1.children
    assert track.title == "Tame Impala - Loser"
    assert track.media_class == MediaClass.TRACK
    assert track.media_content_type == MediaType.TRACK
    assert track.thumbnail == "http://cdn.example.invalid/cover.jpg"
    assert next_page.can_expand is True
    assert next_page.can_play is False
    assert "51" in next_page.title
    assert "120" in next_page.title

    mock_client.browse.reset_mock()
    mock_client.browse.return_value = BrowseNode(
        title="Top Tracks",
        path=charts_path,
        children=(),
        total=120,
        next_start=None,
    )
    await entity.async_browse_media(MediaType.MUSIC, next_page.media_content_id)
    mock_client.browse.assert_awaited_once_with(charts_path, start=50)


async def test_browse_media_interactive_and_error(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """Interactive login forms and sub-container errors return inline notices; root errors raise BrowseError."""
    entity = hass.data[DATA_COMPONENT].get_entity(ENTITY_ID)
    assert entity is not None

    mock_client.browse.return_value = BrowseNode(
        title="Login",
        path="airable:form5",
        children=(MediaItem(kind=ItemKind.VALUE, title="Email", path="airable:form5:username"),),
        interactive=True,
    )
    login_notice = await entity.async_browse_media(MediaType.MUSIC, "ui:/airable_qobuz")
    assert login_notice.title == "Login"
    assert login_notice.children is not None
    assert len(login_notice.children) == 1
    assert login_notice.children[0].can_play is False
    assert login_notice.children[0].can_expand is False
    assert "ATOLL" in login_notice.children[0].title

    mock_client.browse.side_effect = AtollConnectionError("unreachable")
    sub_error_notice = await entity.async_browse_media(MediaType.MUSIC, "ui:/airable_deezer")
    assert sub_error_notice.children is not None
    assert len(sub_error_notice.children) == 1
    assert sub_error_notice.children[0].can_play is False
    assert sub_error_notice.children[0].can_expand is False
    assert "ATOLL" in sub_error_notice.children[0].title

    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN,
        SERVICE_PLAY_MEDIA,
        {
            ATTR_ENTITY_ID: ENTITY_ID,
            ATTR_MEDIA_CONTENT_TYPE: MediaType.APP,
            ATTR_MEDIA_CONTENT_ID: sub_error_notice.children[0].media_content_id,
        },
        blocking=True,
    )
    mock_client.play.assert_not_awaited()
    mock_client.get_data.assert_not_awaited()

    with pytest.raises(BrowseError) as err:
        await entity.async_browse_media()
    assert err.value.translation_key == "browse_failed"


async def test_play_media_from_browse_cache_and_standby(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """Playing a browsed item uses the cached MediaItem and wakes the device when OFF."""
    entity = hass.data[DATA_COMPONENT].get_entity(ENTITY_ID)
    assert entity is not None

    track = MediaItem(
        kind=ItemKind.AUDIO,
        title="Flow",
        path="airable:https://example.invalid/deezer/flow",
        raw={"type": "audio", "title": "Flow", "path": "airable:https://example.invalid/deezer/flow"},
    )
    mock_client.browse.return_value = BrowseNode(
        title="Deezer",
        path="airable:https://example.invalid/deezer",
        children=(track,),
    )
    await entity.async_browse_media(MediaType.MUSIC, "ui:/airable_deezer")

    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN,
        SERVICE_PLAY_MEDIA,
        {
            ATTR_ENTITY_ID: ENTITY_ID,
            ATTR_MEDIA_CONTENT_TYPE: MediaType.CHANNEL,
            ATTR_MEDIA_CONTENT_ID: track.path,
        },
        blocking=True,
    )
    mock_client.play.assert_awaited_once_with(track)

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
        SERVICE_PLAY_MEDIA,
        {
            ATTR_ENTITY_ID: ENTITY_ID,
            ATTR_MEDIA_CONTENT_TYPE: MediaType.CHANNEL,
            ATTR_MEDIA_CONTENT_ID: track.path,
        },
        blocking=True,
    )
    mock_client.power_on.assert_awaited_once_with(track)


async def test_play_media_input_fallback_and_errors(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """play_media resolves physical inputs, falls back to get_data, and rejects non-playable paths."""
    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN,
        SERVICE_PLAY_MEDIA,
        {
            ATTR_ENTITY_ID: ENTITY_ID,
            ATTR_MEDIA_CONTENT_TYPE: MediaType.MUSIC,
            ATTR_MEDIA_CONTENT_ID: "localIn:coaxial1",
        },
        blocking=True,
    )
    mock_client.play.assert_awaited_once_with(mock_client.get_inputs.return_value[1])

    mock_client.play.reset_mock()
    radio_path = "atollfavorites:/airableRadios/fip"
    radio_row = {"type": "audio", "title": "FIP", "path": radio_path}
    mock_client.get_data.return_value = radio_row

    await hass.services.async_call(
        MEDIA_PLAYER_DOMAIN,
        SERVICE_PLAY_MEDIA,
        {
            ATTR_ENTITY_ID: ENTITY_ID,
            ATTR_MEDIA_CONTENT_TYPE: MediaType.CHANNEL,
            ATTR_MEDIA_CONTENT_ID: radio_path,
        },
        blocking=True,
    )
    mock_client.get_data.assert_awaited_once_with(radio_path)
    played_item = mock_client.play.await_args.args[0]
    assert played_item.path == radio_path
    assert played_item.raw == radio_row

    mock_client.get_data.side_effect = AtollApiError("path does not exist")
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            MEDIA_PLAYER_DOMAIN,
            SERVICE_PLAY_MEDIA,
            {
                ATTR_ENTITY_ID: ENTITY_ID,
                ATTR_MEDIA_CONTENT_TYPE: MediaType.TRACK,
                ATTR_MEDIA_CONTENT_ID: "unknown:path",
            },
            blocking=True,
        )

    mock_client.get_data.side_effect = AtollConnectionError("timeout")
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            MEDIA_PLAYER_DOMAIN,
            SERVICE_PLAY_MEDIA,
            {
                ATTR_ENTITY_ID: ENTITY_ID,
                ATTR_MEDIA_CONTENT_TYPE: MediaType.TRACK,
                ATTR_MEDIA_CONTENT_ID: "airable:unreachable",
            },
            blocking=True,
        )
