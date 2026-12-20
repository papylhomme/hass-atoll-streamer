"""
API package for atoll_streamer: a client for the StreamSDK HTTP API of ATOLL streamers.

Exception hierarchy:
    AtollError (base)
    ├── AtollConnectionError (network, timeout, bare HTTP error)
    ├── AtollApiError (the device answered with an error object)
    └── AtollUnsafeOperationError (a call refused because it targets a destructive node)

The coordinator and the entities map them onto Home Assistant exceptions; nothing else
in the integration imports this package.
"""

from .client import AtollClient
from .exceptions import AtollApiError, AtollConnectionError, AtollError, AtollUnsafeOperationError
from .models import (
    BrowseNode,
    DeviceInfo,
    HardwareSettings,
    ItemKind,
    MediaItem,
    PlaybackState,
    PlayerState,
    PowerState,
)

__all__ = [
    "AtollApiError",
    "AtollClient",
    "AtollConnectionError",
    "AtollError",
    "AtollUnsafeOperationError",
    "BrowseNode",
    "DeviceInfo",
    "HardwareSettings",
    "ItemKind",
    "MediaItem",
    "PlaybackState",
    "PlayerState",
    "PowerState",
]
