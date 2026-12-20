"""Async client for ATOLL Signature streamers (StreamUnlimited StreamSDK HTTP API)."""

import asyncio
import ipaddress
import json
import socket
from typing import TYPE_CHECKING, Any, Self

import aiohttp

from .exceptions import AtollApiError, AtollConnectionError, AtollError, AtollUnsafeOperationError
from .models import BrowseNode, DeviceInfo, HardwareSettings, MediaItem, PlaybackState, PlayerState, PowerState

if TYPE_CHECKING:
    from types import TracebackType

PATH_POWER_TARGET = "powermanager:target"
PATH_GO_ONLINE = "powermanager:goOnline"
PATH_GO_NETWORK_STANDBY = "powermanager:goNetworkStandby"
PATH_PLAYER_DATA = "player:player/data"
PATH_PLAYER_PLAYTIME = "player:player/data/playTime"
PATH_PLAYER_CONTROL = "player:player/control"
PATH_VOLUME = "player:volume"
PATH_MAX_VOLUME = "settings:/atoll/maxVolume"
PATH_AUDIO_BALANCE = "settings:/atoll/audioBalance"
PATH_SOFTVOL = "settings:/atoll/softvol"
PATH_MENU_ENTRIES = "settings:/atoll/menuEntries"
PATH_MUTE = "settings:/mediaPlayer/mute"
PATH_LOCAL_IN = "ui:/localIn"
PATH_UI_ROOT = "ui:"
PATH_UI_SETTINGS = "ui:/settings"

#: Substrings of paths that ``set_data`` refuses to touch.
UNSAFE_PATH_PARTS = ("logout", "reset", "goReboot", "goOffline", "fwupdate", "factory")

DEFAULT_BROWSE_LIMIT = 50
MAX_REDIRECTS = 5
_DEFAULT_PAGE_SIZE = 50
_MAX_VOLUME = 100
_MIN_BALANCE = -9
_MAX_BALANCE = 9


class AtollClient:
    """Talk to one ATOLL streamer over its local, unauthenticated HTTP API."""

    def __init__(
        self,
        host: str,
        port: int = 80,
        *,
        session: aiohttp.ClientSession | None = None,
        timeout: float = 10.0,
        browse_timeout: float = 30.0,
    ) -> None:
        """Create a client; the session is created lazily if not given."""
        self._host = host
        self._port = int(port)
        self._session = session
        self._own_session = session is None
        self._timeout = timeout
        self._browse_timeout = browse_timeout
        self._ip: str | None = None

    async def __aenter__(self) -> Self:
        """Enter the async context manager."""
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        """Close the client."""
        await self.close()

    async def close(self) -> None:
        """Close the session if the client created it."""
        if self._own_session and self._session is not None:
            await self._session.close()
            self._session = None

    # ------------------------------------------------------------------ transport

    async def _resolve(self) -> str:
        """Resolve the host to an IPv4 address (the device rejects hostnames)."""
        if self._ip is not None:
            return self._ip
        try:
            ipaddress.ip_address(self._host)
        except ValueError:
            try:
                infos = await asyncio.get_running_loop().getaddrinfo(
                    self._host,
                    self._port,
                    family=socket.AF_INET,
                    type=socket.SOCK_STREAM,
                )
            except OSError as err:
                msg = f"Cannot resolve {self._host}: {err}"
                raise AtollConnectionError(msg) from err
            self._ip = str(infos[0][4][0])
        else:
            self._ip = self._host
        return self._ip

    async def _request(
        self,
        endpoint: str,
        params: dict[str, str],
        *,
        timeout: float | None = None,
    ) -> Any:
        """Perform a GET on ``/api/<endpoint>`` and return the decoded JSON."""
        ip = await self._resolve()
        if self._session is None:
            self._session = aiohttp.ClientSession()
        url = f"http://{ip}:{self._port}/api/{endpoint}"
        client_timeout = aiohttp.ClientTimeout(total=timeout or self._timeout)
        try:
            async with self._session.get(url, params=params, timeout=client_timeout) as resp:
                text = await resp.text()
                status = resp.status
        except (TimeoutError, aiohttp.ClientError, OSError) as err:
            self._ip = None
            msg = f"Error talking to {self._host}: {err!r}"
            raise AtollConnectionError(msg) from err
        try:
            data = json.loads(text) if text else None
        except json.JSONDecodeError:
            data = None
            if status < 400:
                msg = f"Invalid JSON from device: {text[:100]!r}"
                raise AtollError(msg) from None
        if isinstance(data, dict) and isinstance(data.get("error"), dict):
            err_obj = data["error"]
            raise AtollApiError(str(err_obj.get("message", "unknown error")), err_obj.get("name"))
        if status >= 400:
            msg = f"HTTP {status} from {self._host}"
            raise AtollConnectionError(msg)
        return data

    async def get_data(self, path: str, roles: str = "@all") -> dict[str, Any]:
        """Read a node."""
        data = await self._request("getData", {"path": path, "roles": roles})
        return data if isinstance(data, dict) else {"value": data}

    async def get_rows(
        self,
        path: str,
        start: int = 0,
        end: int = _DEFAULT_PAGE_SIZE - 1,
        *,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """Read children of a container (``end`` is inclusive on the device)."""
        data = await self._request(
            "getRows",
            {"path": path, "roles": "@all", "from": str(start), "to": str(end)},
            timeout=timeout or self._browse_timeout,
        )
        return data if isinstance(data, dict) else {}

    async def set_data(self, path: str, role: str, value: Any) -> Any:
        """Write a node or activate an action node."""
        lowered = path.lower()
        if any(part.lower() in lowered for part in UNSAFE_PATH_PARTS):
            msg = f"Refusing to write to {path}"
            raise AtollUnsafeOperationError(msg)
        return await self._request(
            "setData",
            {
                "path": path,
                "role": role,
                "value": json.dumps(value, separators=(",", ":")),
            },
        )

    # ------------------------------------------------------------------ read API

    async def get_device_info(self) -> DeviceInfo:
        """Return model, serial, MAC and firmware."""
        system, name, version = await asyncio.gather(
            self.get_rows("settings:/system", 0, 100),
            self.get_data("settings:/deviceName"),
            self.get_data("settings:/releasetext"),
        )
        values = {
            row["path"].rsplit("/", 1)[-1]: (row.get("value") or {}).get("string_")
            for row in system.get("rows", [])
            if row.get("path")
        }
        return DeviceInfo(
            name=_string(name),
            manufacturer=values.get("manufacturer") or "",
            model=values.get("modelName") or "",
            serial_number=values.get("serialNumber") or "",
            mac_address=values.get("primaryMacAddress") or "",
            firmware=_string(version),
        )

    async def get_power_state(self) -> PowerState:
        """Return the current power target."""
        data = await self.get_data(PATH_POWER_TARGET)
        target = ((data.get("value") or {}).get("powerTarget") or {}).get("target")
        return PowerState.parse(target)

    async def get_state(self) -> PlayerState:
        """Return power, volume, mute and now-playing in one snapshot."""
        power, player, volume, mute = await asyncio.gather(
            self.get_power_state(),
            self.get_data(PATH_PLAYER_DATA),
            self.get_data(PATH_VOLUME),
            self.get_data(PATH_MUTE),
        )
        pvalue = player.get("value") or {}
        playback = PlaybackState.parse(pvalue.get("state"))
        track = pvalue.get("trackRoles") or {}
        current = MediaItem.from_row(track) if track else None
        resource = (track.get("mediaData") or {}).get("activeResource") or {}
        position: int | None = None
        if playback is PlaybackState.PLAYING:
            try:
                pt = await self.get_data(PATH_PLAYER_PLAYTIME)
                position = (pt.get("value") or {}).get("i64_")
            except AtollError:
                position = None
        return PlayerState(
            power=power,
            playback=playback,
            volume=int((volume.get("value") or {}).get("i32_", 0)),
            muted=bool((mute.get("value") or {}).get("bool_", False)),
            current=current,
            codec=resource.get("codec") or resource.get("mimeType"),
            sample_rate=resource.get("sampleFrequency"),
            bits_per_sample=resource.get("bitsPerSample"),
            bit_rate=resource.get("bitRate"),
            duration_ms=resource.get("duration"),
            position_ms=position,
        )

    async def get_max_volume(self) -> int | None:
        """Return the hardware volume limit (0..100), or None if unsupported."""
        try:
            data = await self.get_data(PATH_MAX_VOLUME)
        except AtollApiError:
            return None
        value = (data.get("value") or {}).get("i32_")
        return int(value) if value is not None else None

    async def get_hardware_settings(self) -> HardwareSettings:
        """
        Return ATOLL hardware settings exposed by the active model in one request.

        Reads ``ui:/settings`` rather than ``settings:/atoll`` because StreamSDK
        registers the full cross-model ``settings:/atoll/*`` schema on every unit
        (for example ``audioBalance`` is a silent no-op on the SDA200), whereas
        ``ui:/settings`` only includes the settings active on this hardware.
        """
        try:
            data = await self.get_rows(PATH_UI_SETTINGS, 0, 100)
        except AtollApiError:
            return HardwareSettings()
        max_volume: int | None = None
        audio_balance: int | None = None
        softvol: bool | None = None
        for row in data.get("rows", []):
            path = row.get("path")
            value = row.get("value") or {}
            if path == PATH_MAX_VOLUME and value.get("i32_") is not None:
                max_volume = int(value["i32_"])
            elif path == PATH_AUDIO_BALANCE and value.get("i32_") is not None:
                audio_balance = int(value["i32_"])
            elif path == PATH_SOFTVOL and value.get("bool_") is not None:
                softvol = bool(value["bool_"])
        return HardwareSettings(
            max_volume=max_volume,
            audio_balance=audio_balance,
            softvol=softvol,
        )

    async def get_menu_entries(self) -> dict[str, bool]:
        """Return the enabled state of each physical input under ``settings:/atoll/menuEntries``."""
        try:
            data = await self.get_rows(PATH_MENU_ENTRIES, 0, 100)
        except AtollApiError:
            return {}
        entries: dict[str, bool] = {}
        containers: list[tuple[str, str]] = []
        prefix = f"{PATH_MENU_ENTRIES}/"
        for row in data.get("rows", []):
            path = row.get("path")
            if not isinstance(path, str) or not path.startswith(prefix):
                continue
            rel = path[len(prefix) :]
            value = row.get("value") or {}
            if rel.endswith("/enabled") and value.get("bool_") is not None:
                entry_id = rel.removesuffix("/enabled")
                if entry_id and "/" not in entry_id:
                    entries[entry_id] = bool(value["bool_"])
            elif "/" not in rel and row.get("type") == "container":
                containers.append((rel, f"{path}/enabled"))
        if containers:
            results = await asyncio.gather(
                *(self._get_bool_node(enabled_path) for _, enabled_path in containers),
            )
            for (entry_id, _), enabled in zip(containers, results, strict=True):
                if enabled is not None:
                    entries[entry_id] = enabled
        return entries

    async def _get_bool_node(self, path: str) -> bool | None:
        """Read a single boolean node, returning None if the device rejects the path."""
        try:
            data = await self.get_data(path)
        except AtollApiError:
            return None
        value = (data.get("value") or {}).get("bool_")
        return bool(value) if value is not None else None

    async def get_inputs(self) -> list[MediaItem]:
        """Return the enabled physical inputs (optical, coaxial, line...)."""
        return list((await self.browse(PATH_LOCAL_IN)).children)

    # ------------------------------------------------------------------ control

    async def power_on(self, source: MediaItem | None = None, *, wait: float = 15.0) -> None:
        """
        Wake the device.

        The device does not restore its last input, so pass ``source``.
        """
        await self.set_data(PATH_GO_ONLINE, "activate", {"type": "bool_", "bool_": True})
        loop = asyncio.get_running_loop()
        deadline = loop.time() + wait
        while await self.get_power_state() is not PowerState.ONLINE:
            if loop.time() > deadline:
                msg = "Device did not come online"
                raise AtollConnectionError(msg)
            await asyncio.sleep(0.5)
        if source is not None:
            await self.play(source)

    async def power_off(self) -> None:
        """Put the device in network standby (it stays reachable and can be woken)."""
        await self.set_data(PATH_GO_NETWORK_STANDBY, "activate", {"type": "bool_", "bool_": True})

    async def set_volume(self, level: int) -> None:
        """Set the volume (0..100)."""
        if not 0 <= level <= _MAX_VOLUME:
            msg = "volume must be between 0 and 100"
            raise ValueError(msg)
        await self.set_data(PATH_VOLUME, "value", {"type": "i32_", "i32_": level})

    async def set_max_volume(self, level: int) -> None:
        """Set the hardware volume limit (0..100)."""
        if not 0 <= level <= _MAX_VOLUME:
            msg = "max volume must be between 0 and 100"
            raise ValueError(msg)
        await self.set_data(PATH_MAX_VOLUME, "value", {"type": "i32_", "i32_": level})

    async def set_audio_balance(self, balance: int) -> None:
        """Set the audio balance (-9..9)."""
        if not _MIN_BALANCE <= balance <= _MAX_BALANCE:
            msg = f"audio balance must be between {_MIN_BALANCE} and {_MAX_BALANCE}"
            raise ValueError(msg)
        await self.set_data(PATH_AUDIO_BALANCE, "value", {"type": "i32_", "i32_": balance})

    async def set_softvol(self, enabled: bool) -> None:
        """Enable or disable digital output volume control (softvol)."""
        await self.set_data(PATH_SOFTVOL, "value", {"type": "bool_", "bool_": enabled})

    async def set_menu_entry_enabled(self, entry_id: str, enabled: bool) -> None:
        """Enable or disable a physical input in the streamer menu."""
        if not entry_id or "/" in entry_id or ".." in entry_id:
            msg = f"Invalid menu entry id: {entry_id!r}"
            raise ValueError(msg)
        await self.set_data(
            f"{PATH_MENU_ENTRIES}/{entry_id}/enabled",
            "value",
            {"type": "bool_", "bool_": enabled},
        )

    async def set_mute(self, muted: bool) -> None:
        """Mute or unmute."""
        await self.set_data(PATH_MUTE, "value", {"type": "bool_", "bool_": muted})

    async def play(self, item: MediaItem) -> int | None:
        """Play an audio item (an input or a streaming track); returns the stream id."""
        if not item.playable:
            msg = f"{item.title!r} is not playable (kind={item.kind})"
            raise ValueError(msg)
        result = await self.set_data(PATH_PLAYER_CONTROL, "activate", {"control": "play", "mediaRoles": item.raw})
        return result if isinstance(result, int) else None

    async def control(self, command: str) -> None:
        """Send a bare transport command (``pause``, ``stop``, ``next``...)."""
        await self.set_data(PATH_PLAYER_CONTROL, "activate", {"control": command})

    async def toggle_pause(self) -> None:
        """Toggle pause: the device's ``pause`` control pauses *and* resumes."""
        await self.control("pause")

    async def pause(self) -> None:
        """Pause playback (no-op unless playing)."""
        if (await self.get_state()).playback is PlaybackState.PLAYING:
            await self.toggle_pause()

    async def resume(self) -> None:
        """
        Resume playback (no-op unless paused).

        A bare ``play`` control is rejected by the device, so this toggles.
        """
        if (await self.get_state()).playback is PlaybackState.PAUSED:
            await self.toggle_pause()

    async def stop(self) -> None:
        """Stop playback."""
        await self.control("stop")

    async def next_track(self) -> None:
        """
        Skip to the next track.

        Raises ``AtollApiError`` ("Control is not supported") when the item was
        played on its own and there is no queue.
        """
        await self.control("next")

    async def previous_track(self) -> None:
        """Restart the current track or go back (device dependent)."""
        await self.control("previous")

    # ------------------------------------------------------------------ browse

    async def browse(
        self,
        path: str | None = None,
        *,
        start: int = 0,
        limit: int = DEFAULT_BROWSE_LIMIT,
        include_settings: bool = False,
    ) -> BrowseNode:
        """
        List one window of a container, following redirects (Airable).

        ``path=None`` lists the root (inputs and every service). At most ``limit``
        rows are fetched starting at ``start``; the device caps a response at
        about 30 rows for Airable, so a window may take several requests, but the
        total work is bounded by ``limit``. Use ``node.total`` / ``node.has_more``
        / ``node.next_start`` to page, or ``browse_all`` to opt in to more.

        Forms and messages (e.g. a service that is not logged in) come back with
        ``interactive=True`` and are never submitted.
        """
        if start < 0 or limit < 1:
            msg = "start must be >= 0 and limit >= 1"
            raise ValueError(msg)
        target = path or PATH_UI_ROOT
        interactive = False
        hops = 0
        rows: list[dict[str, Any]] = []
        title = ""
        total: int | None = None
        end = start + limit  # exclusive
        position = start
        while position < end:
            page = await self.get_rows(target, position, end - 1)
            redirect = page.get("rowsRedirect")
            if redirect:
                hops += 1
                if hops > MAX_REDIRECTS:
                    msg = f"Too many redirects while browsing {path or PATH_UI_ROOT}"
                    raise AtollError(msg)
                interactive = interactive or str(redirect).startswith(("airable:form", "airable:message"))
                target = str(redirect)
                continue
            roles = page.get("roles") or {}
            title = title or str(roles.get("title") or "")
            total = page.get("rowsCount", total)
            batch = page.get("rows") or []
            rows.extend(batch)
            position += len(batch)
            if not batch or (total is not None and position >= total):
                break
        rows = rows[:limit]  # never trust the device to honour ``to``
        position = min(position, end)
        has_more = total is not None and position < total
        children = tuple(
            item for item in (MediaItem.from_row(r) for r in rows) if include_settings or item.path != PATH_UI_SETTINGS
        )
        return BrowseNode(
            title=title,
            path=target,
            children=children,
            total=total,
            interactive=interactive,
            next_start=position if has_more else None,
        )

    async def browse_all(
        self,
        path: str | None = None,
        *,
        max_items: int = 500,
        include_settings: bool = False,
    ) -> BrowseNode:
        """
        Collect up to ``max_items`` rows of a container (explicit opt-in).

        Check ``node.has_more`` to know whether the container was truncated.
        """
        return await self.browse(path, limit=max_items, include_settings=include_settings)


def _string(data: dict[str, Any]) -> str:
    """Extract a ``string_`` value from a getData reply."""
    return str((data.get("value") or {}).get("string_") or "")
