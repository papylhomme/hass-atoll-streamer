"""Typed models for the ATOLL StreamSDK API."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class PowerState(StrEnum):
    """Value of ``powermanager:target``."""

    ONLINE = "online"
    NETWORK_STANDBY = "networkStandby"
    OTHER = "other"

    @classmethod
    def parse(cls, value: str | None) -> PowerState:
        """Parse a device value, mapping unknown values to ``OTHER``."""
        try:
            return cls(value or "")
        except ValueError:
            return cls.OTHER


class PlaybackState(StrEnum):
    """Value of ``player:player/data`` ``state``."""

    PLAYING = "playing"
    PAUSED = "paused"
    STOPPED = "stopped"
    TRANSITIONING = "transitioning"
    OTHER = "other"

    @classmethod
    def parse(cls, value: str | None) -> PlaybackState:
        """Parse a device value, mapping unknown values to ``OTHER``."""
        try:
            return cls(value or "")
        except ValueError:
            return cls.OTHER


class ItemKind(StrEnum):
    """Type of a browse row."""

    AUDIO = "audio"
    CONTAINER = "container"
    ACTION = "action"
    VALUE = "value"
    HEADER = "header"
    WWW = "www"
    OTHER = "other"

    @classmethod
    def parse(cls, value: str | None) -> ItemKind:
        """Parse a row ``type``, mapping unknown values to ``OTHER``."""
        try:
            return cls(value or "")
        except ValueError:
            return cls.OTHER


@dataclass(frozen=True, slots=True)
class DeviceInfo:
    """Static information about the device."""

    name: str
    manufacturer: str
    model: str
    serial_number: str
    mac_address: str
    firmware: str


@dataclass(frozen=True, slots=True)
class MediaItem:
    """
    A row returned by ``getRows`` (input, track, container, action...).

    ``raw`` is the untouched device row; ``AtollClient.play`` sends it back as is.
    """

    kind: ItemKind
    title: str
    path: str | None
    icon: str | None = None
    artist: str | None = None
    album: str | None = None
    service_id: str | None = None
    raw: dict[str, Any] = field(default_factory=dict, compare=False, repr=False)

    @property
    def playable(self) -> bool:
        """Whether ``AtollClient.play`` accepts this item."""
        return self.kind is ItemKind.AUDIO

    @property
    def browsable(self) -> bool:
        """Whether ``AtollClient.browse`` can open this item."""
        return self.kind is ItemKind.CONTAINER and self.path is not None

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> MediaItem:
        """Build an item from a device row (or a ``trackRoles`` object)."""
        media = row.get("mediaData") or {}
        meta = media.get("metaData") or {}
        return cls(
            kind=ItemKind.parse(row.get("type")),
            title=str(row.get("title") or ""),
            path=row.get("path"),
            icon=row.get("icon") or meta.get("albumCoverUri"),
            artist=meta.get("artist"),
            album=meta.get("album"),
            service_id=meta.get("serviceID"),
            raw=row,
        )


@dataclass(frozen=True, slots=True)
class BrowseNode:
    """A container and its (possibly paginated) children."""

    title: str
    path: str
    children: tuple[MediaItem, ...]
    total: int | None = None
    #: True when the device answered with a form/message (login required...).
    interactive: bool = False
    #: Offset to pass as ``start`` for the next window, ``None`` when complete.
    next_start: int | None = None

    @property
    def has_more(self) -> bool:
        """Whether more rows exist after this window."""
        return self.next_start is not None


@dataclass(frozen=True, slots=True)
class HardwareSettings:
    """Hardware configuration nodes exposed under ``settings:/atoll``."""

    max_volume: int | None = None
    audio_balance: int | None = None
    softvol: bool | None = None
    menu_entries: dict[str, bool] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class PlayerState:
    """Snapshot of power, volume and now-playing."""

    power: PowerState
    playback: PlaybackState
    volume: int
    muted: bool
    current: MediaItem | None = None
    codec: str | None = None
    sample_rate: int | None = None
    bits_per_sample: int | None = None
    bit_rate: int | None = None
    duration_ms: int | None = None
    position_ms: int | None = None

    @property
    def is_on(self) -> bool:
        """Whether the device is fully online."""
        return self.power is PowerState.ONLINE
