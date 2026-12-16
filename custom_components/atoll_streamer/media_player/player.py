"""Media player for the ATOLL streamer."""

from dataclasses import replace
from datetime import datetime
from typing import TYPE_CHECKING

from custom_components.atoll_streamer.api import MediaItem, PlaybackState, PowerState
from custom_components.atoll_streamer.const import DOMAIN
from custom_components.atoll_streamer.entity import AtollStreamerEntity
from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityDescription,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import dt as dt_util

if TYPE_CHECKING:
    from custom_components.atoll_streamer.api import PlayerState

SUPPORTED_FEATURES = (
    MediaPlayerEntityFeature.TURN_ON
    | MediaPlayerEntityFeature.TURN_OFF
    | MediaPlayerEntityFeature.VOLUME_SET
    | MediaPlayerEntityFeature.VOLUME_MUTE
    | MediaPlayerEntityFeature.VOLUME_STEP
    | MediaPlayerEntityFeature.PLAY
    | MediaPlayerEntityFeature.PAUSE
    | MediaPlayerEntityFeature.STOP
    | MediaPlayerEntityFeature.NEXT_TRACK
    | MediaPlayerEntityFeature.PREVIOUS_TRACK
    | MediaPlayerEntityFeature.SELECT_SOURCE
)

VOLUME_STEP = 0.02

ENTITY_DESCRIPTIONS: tuple[MediaPlayerEntityDescription, ...] = (
    MediaPlayerEntityDescription(
        key="player",
        name=None,
        device_class=MediaPlayerDeviceClass.RECEIVER,
    ),
)

_PLAYBACK_STATES = {
    PlaybackState.PLAYING: MediaPlayerState.PLAYING,
    PlaybackState.TRANSITIONING: MediaPlayerState.BUFFERING,
    PlaybackState.PAUSED: MediaPlayerState.PAUSED,
}


class AtollStreamerMediaPlayer(MediaPlayerEntity, AtollStreamerEntity):
    """The streamer: power, volume, inputs and transport controls."""

    _attr_supported_features = SUPPORTED_FEATURES
    _attr_volume_step = VOLUME_STEP
    _attr_media_content_type = MediaType.MUSIC

    _position_updated_at: datetime | None = None

    @property
    def _player(self) -> PlayerState:
        """Return the latest player snapshot."""
        return self.coordinator.data.state

    @property
    def state(self) -> MediaPlayerState:
        """Return off while in standby, otherwise the playback state."""
        player = self._player
        if player.power is not PowerState.ONLINE:
            return MediaPlayerState.OFF
        return _PLAYBACK_STATES.get(player.playback, MediaPlayerState.IDLE)

    @property
    def volume_level(self) -> float:
        """Return the volume as a fraction."""
        return self._player.volume / 100

    @property
    def is_volume_muted(self) -> bool:
        """Return whether the device is muted."""
        return self._player.muted

    @property
    def source_list(self) -> list[str]:
        """Return the names of the physical inputs."""
        return [item.title for item in self.coordinator.data.inputs]

    @property
    def source(self) -> str | None:
        """Return the input being played, if the current item is one of them."""
        current = self._player.current
        if current is None or self.state is MediaPlayerState.OFF:
            return None
        for item in self.coordinator.data.inputs:
            if item.path is not None and item.path == current.path:
                return item.title
        return None

    @property
    def media_title(self) -> str | None:
        """Return the title of the current item."""
        current = self._player.current
        return (current.title or None) if current else None

    @property
    def media_artist(self) -> str | None:
        """Return the artist of the current item."""
        return self._player.current.artist if self._player.current else None

    @property
    def media_album_name(self) -> str | None:
        """Return the album of the current item."""
        return self._player.current.album if self._player.current else None

    @property
    def media_image_url(self) -> str | None:
        """Return the cover art of the current item."""
        current = self._player.current
        icon = current.icon if current else None
        return icon if icon and icon.startswith(("http://", "https://")) else None

    @property
    def media_duration(self) -> int | None:
        """Return the duration of the current item in seconds."""
        duration = self._player.duration_ms
        return duration // 1000 if duration else None

    @property
    def media_position(self) -> int | None:
        """Return the playback position in seconds."""
        position = self._player.position_ms
        return position // 1000 if position is not None else None

    @property
    def media_position_updated_at(self) -> datetime | None:
        """Return when the position was read."""
        return self._position_updated_at

    def _handle_coordinator_update(self) -> None:
        """Record when the playback position was read."""
        self._position_updated_at = dt_util.utcnow()
        super()._handle_coordinator_update()

    async def async_turn_on(self) -> None:
        """Wake the device; it does not restore its last input."""
        await self._async_write(lambda client: client.power_on(), "media_player_command_failed")

    async def async_turn_off(self) -> None:
        """Put the device in network standby and update state optimistically."""
        await self._async_write(lambda client: client.power_off(), "media_player_command_failed", refresh=False)
        self.coordinator.async_set_updated_data(
            replace(
                self.coordinator.data,
                state=replace(
                    self._player,
                    power=PowerState.NETWORK_STANDBY,
                    playback=PlaybackState.STOPPED,
                ),
            ),
        )

    async def async_set_volume_level(self, volume: float) -> None:
        """Set the volume."""
        await self._async_write(lambda client: client.set_volume(round(volume * 100)), "media_player_command_failed")

    async def async_mute_volume(self, mute: bool) -> None:
        """Mute or unmute."""
        await self._async_write(lambda client: client.set_mute(mute), "media_player_command_failed")

    async def async_media_play(self) -> None:
        """Resume playback."""
        await self._async_write(lambda client: client.resume(), "media_player_command_failed")

    async def async_media_pause(self) -> None:
        """Pause playback."""
        await self._async_write(lambda client: client.pause(), "media_player_command_failed")

    async def async_media_stop(self) -> None:
        """Stop playback."""
        await self._async_write(lambda client: client.stop(), "media_player_command_failed")

    async def async_media_next_track(self) -> None:
        """Skip to the next track."""
        await self._async_write(lambda client: client.next_track(), "media_player_command_failed")

    async def async_media_previous_track(self) -> None:
        """Go back to the previous track."""
        await self._async_write(lambda client: client.previous_track(), "media_player_command_failed")

    async def async_select_source(self, source: str) -> None:
        """Play an input, waking the device first when it is in standby."""
        item = self._find_input(source)
        if self.state is MediaPlayerState.OFF:
            await self._async_write(lambda client: client.power_on(item), "media_player_command_failed")
        else:
            await self._async_write(lambda client: client.play(item), "media_player_command_failed")

    def _find_input(self, source: str) -> MediaItem:
        """
        Return the input with this name.

        Returns:
            The matching input.

        Raises:
            ServiceValidationError: If the device has no such input.

        """
        for item in self.coordinator.data.inputs:
            if item.title == source:
                return item
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_source",
            translation_placeholders={"source": source},
        )
