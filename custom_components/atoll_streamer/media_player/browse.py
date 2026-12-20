"""Helpers to convert ATOLL StreamSDK browse trees to Home Assistant BrowseMedia."""

from typing import TYPE_CHECKING

from custom_components.atoll_streamer.api.client import DEFAULT_BROWSE_LIMIT
from homeassistant.components.media_player import BrowseMedia, MediaClass, MediaType

if TYPE_CHECKING:
    from custom_components.atoll_streamer.api import BrowseNode, MediaItem

_PAGE_PREFIX = "atoll_page:"
_NOTICE_PREFIX = "atoll_notice:"


def is_notice_id(media_content_id: str) -> bool:
    """Return whether ``media_content_id`` refers to a non-playable browse notice."""
    return media_content_id.startswith(_NOTICE_PREFIX)


def parse_browse_target(media_content_id: str | None) -> tuple[str | None, int]:
    """
    Split a Home Assistant ``media_content_id`` into a StreamSDK path and start offset.

    Returns:
        A ``(path, start)`` tuple; ``path`` is ``None`` for the root container.

    """
    if not media_content_id:
        return None, 0
    if media_content_id.startswith(_PAGE_PREFIX):
        remainder = media_content_id[len(_PAGE_PREFIX) :]
        start_str, sep, path = remainder.partition(":")
        if sep and path and start_str.isdigit():
            return path, int(start_str)
    return media_content_id, 0


def format_page_id(path: str, start: int) -> str:
    """Encode a container path and pagination offset as a ``media_content_id``."""
    return f"{_PAGE_PREFIX}{start}:{path}"


def format_thumbnail(icon: str | None) -> str | None:
    """Return ``icon`` only when it is an HTTP(S) URL usable by the frontend."""
    return icon if icon and icon.startswith(("http://", "https://")) else None


def _item_title(item: MediaItem) -> str:
    """Format a playable or browsable item title for the Media Browser."""
    if item.playable and item.artist and not item.title.lower().startswith(item.artist.lower()):
        return f"{item.artist} - {item.title}"
    return item.title


def _item_to_browse_media(item: MediaItem) -> BrowseMedia | None:
    """Convert one StreamSDK row into a ``BrowseMedia`` child, or ``None`` if unsupported."""
    if item.path is None:
        return None
    if item.playable:
        is_broadcast = item.raw.get("audioType") == "audioBroadcast"
        return BrowseMedia(
            media_class=MediaClass.CHANNEL if is_broadcast else MediaClass.TRACK,
            media_content_id=item.path,
            media_content_type=MediaType.CHANNEL if is_broadcast else MediaType.TRACK,
            title=_item_title(item),
            can_play=True,
            can_expand=False,
            thumbnail=format_thumbnail(item.icon),
        )
    if item.browsable:
        return BrowseMedia(
            media_class=MediaClass.DIRECTORY,
            media_content_id=item.path,
            media_content_type=MediaType.MUSIC,
            title=item.title,
            can_play=False,
            can_expand=True,
            thumbnail=format_thumbnail(item.icon),
        )
    return None


def _next_page_item(node: BrowseNode, page_size: int) -> BrowseMedia | None:
    """Build a synthetic browsable container for the next page when ``node.has_more``."""
    if node.next_start is None:
        return None
    start_1based = node.next_start + 1
    if node.total is not None:
        end_1based = min(node.next_start + page_size, node.total)
        title = f"Next page ({start_1based}\u2013{end_1based} of {node.total})"
    else:
        title = f"Next page ({start_1based}+)"
    return BrowseMedia(
        media_class=MediaClass.DIRECTORY,
        media_content_id=format_page_id(node.path, node.next_start),
        media_content_type=MediaType.MUSIC,
        title=title,
        can_play=False,
        can_expand=True,
    )


def build_browse_media(
    node: BrowseNode,
    *,
    is_root: bool,
    root_title: str,
    page_size: int = DEFAULT_BROWSE_LIMIT,
) -> BrowseMedia:
    """Convert a ``BrowseNode`` into a Home Assistant ``BrowseMedia`` container."""
    children: list[BrowseMedia] = []
    child_classes: set[MediaClass | str] = set()
    for item in node.children:
        child = _item_to_browse_media(item)
        if child is not None:
            children.append(child)
            child_classes.add(child.media_class)

    next_page = _next_page_item(node, page_size)
    if next_page is not None:
        children.append(next_page)

    children_media_class: MediaClass | str = next(iter(child_classes)) if len(child_classes) == 1 else MediaClass.MUSIC
    title = root_title if is_root else (node.title or root_title)

    return BrowseMedia(
        media_class=MediaClass.MUSIC if is_root else MediaClass.DIRECTORY,
        media_content_id=node.path,
        media_content_type=MediaType.MUSIC,
        title=title,
        can_play=False,
        can_expand=True,
        children=children,
        children_media_class=children_media_class,
    )


def build_browse_notice(path: str, title: str, message: str) -> BrowseMedia:
    """Build a non-playable notice container so the Media Browser dialog stays open."""
    return BrowseMedia(
        media_class=MediaClass.DIRECTORY,
        media_content_id=path,
        media_content_type=MediaType.MUSIC,
        title=title,
        can_play=False,
        can_expand=True,
        children=[
            BrowseMedia(
                media_class=MediaClass.APP,
                media_content_id=f"{_NOTICE_PREFIX}{path}",
                media_content_type=MediaType.APP,
                title=message,
                can_play=False,
                can_expand=False,
            ),
        ],
        children_media_class=MediaClass.APP,
    )
