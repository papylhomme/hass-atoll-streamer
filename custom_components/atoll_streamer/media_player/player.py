"""Media player for the ATOLL streamer."""

from collections import OrderedDict
from dataclasses import replace
from datetime import datetime
from typing import TYPE_CHECKING, Any

from custom_components.atoll_streamer.api import AtollApiError, AtollError, MediaItem, PlaybackState, PowerState
from custom_components.atoll_streamer.const import DOMAIN
from custom_components.atoll_streamer.entity import AtollStreamerEntity
from homeassistant.components.media_player import (
    BrowseError,
    BrowseMedia,
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityDescription,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import dt as dt_util

from .browse import build_browse_media, build_browse_notice, format_thumbnail, is_notice_id, parse_browse_target

if TYPE_CHECKING:
    from collections.abc import Iterable

    from custom_components.atoll_streamer.api import PlayerState
    from custom_components.atoll_streamer.coordinator import AtollStreamerDataUpdateCoordinator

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
    | MediaPlayerEntityFeature.BROWSE_MEDIA
    | MediaPlayerEntityFeature.PLAY_MEDIA
)

VOLUME_STEP = 0.02
_MAX_BROWSE_CACHE = 500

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

    def __init__(
        self,
        coordinator: AtollStreamerDataUpdateCoordinator,
        entity_description: MediaPlayerEntityDescription,
    ) -> None:
        """Initialize the media player entity and its bounded browse-item cache."""
        super().__init__(coordinator, entity_description)
        self._browse_cache: OrderedDict[str, MediaItem] = OrderedDict()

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
        return format_thumbnail(current.icon if current else None)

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
        await self._async_play_item(item)

    async def async_browse_media(
        self,
        media_content_type: MediaType | str | None = None,
        media_content_id: str | None = None,
    ) -> BrowseMedia:
        """
        Return a Home Assistant BrowseMedia tree for the requested StreamSDK container.

        Login-required services and sub-container failures return an inline notice
        container instead of raising ``BrowseError``, keeping the Media Browser
        dialog open so the user can navigate back.

        Returns:
            The browsed container and its playable or browsable children.

        Raises:
            BrowseError: If the root container cannot be loaded from the device.

        """
        del media_content_type
        path, start = parse_browse_target(media_content_id)
        client = self.coordinator.config_entry.runtime_data.client
        info = self.coordinator.config_entry.runtime_data.device_info
        root_title = info.name or self.coordinator.config_entry.title
        try:
            node = await client.browse(path, start=start)
        except AtollError as exception:
            if path is None:
                raise BrowseError(
                    translation_domain=DOMAIN,
                    translation_key="browse_failed",
                ) from exception
            message = await self._async_exception_message(
                "browse_failed",
                "Failed to browse media on the ATOLL streamer.",
            )
            return build_browse_notice(path, root_title, message)

        if node.interactive:
            message = await self._async_exception_message(
                "browse_login_required",
                "Sign in via the ATOLL companion app to browse this service.",
            )
            return build_browse_notice(node.path, node.title or root_title, message)

        self._remember_playable_items(node.children)
        return build_browse_media(
            node,
            is_root=path is None and start == 0,
            root_title=root_title,
        )

    async def _async_exception_message(self, key: str, fallback: str) -> str:
        """Return the localized exception message for ``key`` in Home Assistant's language."""
        translations = await async_get_translations(
            self.hass,
            self.hass.config.language,
            "exceptions",
            {DOMAIN},
        )
        return translations.get(f"component.{DOMAIN}.exceptions.{key}.message", fallback)

    async def async_play_media(
        self,
        media_type: MediaType | str,
        media_id: str,
        **kwargs: Any,
    ) -> None:
        """Play a browsed item or StreamSDK path, waking the device first when in standby."""
        del media_type, kwargs
        if is_notice_id(media_id):
            return
        item = await self._async_resolve_media_item(media_id)
        await self._async_play_item(item)

    async def _async_play_item(self, item: MediaItem) -> None:
        """Start playing an audio item, waking the device when it is in standby."""
        if self.state is MediaPlayerState.OFF:
            await self._async_write(lambda client: client.power_on(item), "media_player_command_failed")
        else:
            await self._async_write(lambda client: client.play(item), "media_player_command_failed")

    def _remember_playable_items(self, items: Iterable[MediaItem]) -> None:
        """Cache playable items by path for subsequent ``play_media`` calls."""
        for item in items:
            if not item.playable or not item.path:
                continue
            self._browse_cache[item.path] = item
            self._browse_cache.move_to_end(item.path)
            while len(self._browse_cache) > _MAX_BROWSE_CACHE:
                self._browse_cache.popitem(last=False)

    async def _async_resolve_media_item(self, media_id: str) -> MediaItem:
        """
        Resolve a ``media_id`` to a playable ``MediaItem``.

        Returns:
            The matching playable ``MediaItem``.

        Raises:
            ServiceValidationError: If ``media_id`` cannot be resolved to a playable audio item.
            HomeAssistantError: If the device cannot be reached during lookup.

        """
        if (cached := self._browse_cache.get(media_id)) is not None:
            self._browse_cache.move_to_end(media_id)
            return cached

        for item in self.coordinator.data.inputs:
            if item.path == media_id:
                return item

        client = self.coordinator.config_entry.runtime_data.client
        try:
            data = await client.get_data(media_id)
        except AtollApiError as exception:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_media_id",
                translation_placeholders={"media_id": media_id},
            ) from exception
        except AtollError as exception:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="media_player_command_failed",
            ) from exception

        row = data.get("roles") if isinstance(data.get("roles"), dict) else data
        if isinstance(row, dict):
            item = MediaItem.from_row(row)
            if item.playable:
                if item.path is None:
                    item = replace(item, path=media_id)
                self._remember_playable_items((item,))
                return item

        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_media_id",
            translation_placeholders={"media_id": media_id},
        )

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
