"""Offline unit tests for AtollClient against recorded (scrubbed) device responses."""

from collections.abc import AsyncGenerator
import ipaddress
import json
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import aiohttp
from aiohttp import web
from aiohttp.test_utils import TestServer
import pytest

from custom_components.atoll_streamer.api import (
    AtollApiError,
    AtollClient,
    AtollConnectionError,
    AtollError,
    AtollUnsafeOperationError,
    HardwareSettings,
    ItemKind,
    MediaItem,
    PlaybackState,
    PowerState,
)
from custom_components.atoll_streamer.api.client import DEFAULT_BROWSE_LIMIT

FIXTURES_DIR = Path(__file__).parent / "fixtures"
AIRABLE_ROOT = "airable:https://1234567890.airable.io"


def _fixture(name: str) -> str:
    return (FIXTURES_DIR / f"{name}.json").read_text(encoding="utf-8")


class FakeDevice:
    """Route StreamSDK HTTP requests to recorded fixtures and record writes."""

    def __init__(self) -> None:
        """Initialize the fake device route table."""
        self.writes: list[tuple[str, str, Any]] = []
        self.state_override: dict[str, str] = {}
        self.last_host: str | None = None
        self.routes: dict[tuple[str, str, str | None], str] = {
            ("getRows", "settings:/system", None): "system_rows",
            ("getData", "settings:/deviceName", None): "device_name",
            ("getData", "settings:/releasetext", None): "release",
            ("getData", "powermanager:target", None): "power",
            ("getData", "player:player/data", None): "player_optical",
            ("getData", "player:volume", None): "volume",
            ("getData", "settings:/mediaPlayer/mute", None): "mute",
            ("getRows", "ui:/localIn", None): "local_in",
            ("getRows", "ui:", None): "ui_root",
            ("getRows", "ui:/airable_deezer", None): "deezer_redirect",
            ("getRows", f"{AIRABLE_ROOT}/deezer", None): "deezer_root",
            ("getRows", "ui:/airable_qobuz", None): "qobuz_redirect",
            ("getRows", f"{AIRABLE_ROOT}/qobuz", None): "qobuz_service",
            ("getRows", "airable:form5", None): "qobuz_form",
            ("getRows", f"{AIRABLE_ROOT}/deezer/charts/tracks", "0"): "charts_page1",
            ("getRows", f"{AIRABLE_ROOT}/deezer/charts/tracks", "3"): "charts_page2",
            ("getData", "player:player/data/playTime", None): "playtime",
            ("getData", "settings:/atoll/maxVolume", None): "max_volume",
            ("getRows", "ui:/settings", None): "ui_settings",
            ("getRows", "settings:/atoll/menuEntries", None): "menu_entries",
            ("getData", "settings:/atoll/menuEntries/coaxial1/enabled", None): "bool_true",
            ("getData", "settings:/atoll/menuEntries/line1/enabled", None): "bool_false",
            ("getData", "settings:/atoll/menuEntries/optical1/enabled", None): "bool_true",
        }

    async def handle(self, request: web.Request) -> web.Response:
        """Handle one StreamSDK API request."""
        host = request.headers["Host"].rsplit(":", 1)[0]
        self.last_host = host
        try:
            ipaddress.ip_address(host)
        except ValueError:  # the real device answers 403 to a hostname
            return web.Response(status=403)
        query = dict(request.query)
        endpoint = request.match_info["endpoint"]
        path = query["path"]
        if endpoint == "setData":
            self.writes.append((path, query["role"], json.loads(query["value"])))
            return web.Response(text="null", content_type="application/json")
        if path in self.state_override:
            return web.Response(text=self.state_override[path], content_type="application/json")
        if endpoint == "getRows" and (endpoint, path, query["from"]) in self.routes:
            return web.Response(
                text=_fixture(self.routes[(endpoint, path, query["from"])]),
                content_type="application/json",
            )
        name = self.routes.get((endpoint, path, None))
        if name == "playtime":
            return web.Response(
                text='{"value":{"type":"i64_","i64_":1234},"type":"value"}',
                content_type="application/json",
            )
        if name == "max_volume":
            return web.Response(
                text='{"value":{"type":"i32_","i32_":60},"type":"value"}',
                content_type="application/json",
            )
        if name == "bool_true":
            return web.Response(
                text='{"value":{"type":"bool_","bool_":true},"type":"value"}',
                content_type="application/json",
            )
        if name == "bool_false":
            return web.Response(
                text='{"value":{"type":"bool_","bool_":false},"type":"value"}',
                content_type="application/json",
            )
        if name is None:
            return web.Response(status=500, text=_fixture("bad_path"), content_type="application/json")
        return web.Response(text=_fixture(name), content_type="application/json")


@pytest.fixture
def device() -> FakeDevice:
    """Return a fresh fake StreamSDK device."""
    return FakeDevice()


@pytest.fixture
async def server(device: FakeDevice, socket_enabled: None) -> AsyncGenerator[TestServer]:
    """Start a local aiohttp TestServer backed by FakeDevice."""
    app = web.Application()
    app.router.add_get("/api/{endpoint}", device.handle)
    srv = TestServer(app, host="127.0.0.1")
    await srv.start_server()
    yield srv
    await srv.close()


@pytest.fixture
async def client(server: TestServer) -> AsyncGenerator[AtollClient]:
    """Return an AtollClient connected to the local fake server."""
    assert server.port is not None
    async with AtollClient("127.0.0.1", server.port) as api_client:
        yield api_client


async def test_device_info(client: AtollClient) -> None:
    """Device info reads name, model, manufacturer, serial, MAC, and firmware."""
    info = await client.get_device_info()
    assert info.name == "SDA200 Salon"
    assert info.model == "SDA200"
    assert info.manufacturer == "ATOLL Electronique"
    assert info.firmware == "2.7.2"
    assert info.serial_number == "0000000000"
    assert info.mac_address == "00:00:00:00:00:00"


async def test_state_optical(client: AtollClient) -> None:
    """Player state parses power, playback, volume, mute, current item, and playtime."""
    state = await client.get_state()
    assert state.power is PowerState.ONLINE
    assert state.is_on
    assert state.playback is PlaybackState.PLAYING
    assert state.volume == 13
    assert state.muted is False
    assert state.current is not None
    assert state.current.title == "Optique 1"
    assert state.current.path == "ui:/optical1"
    assert state.sample_rate == 88200
    assert state.position_ms == 1234


async def test_state_standby(client: AtollClient, device: FakeDevice) -> None:
    """Network standby reports is_on=False, stopped playback, and no current item."""
    device.state_override["powermanager:target"] = json.dumps(
        {"value": {"powerTarget": {"target": "networkStandby"}, "type": "powerTarget"}}
    )
    device.state_override["player:player/data"] = json.dumps(
        {"value": {"state": "stopped", "trackRoles": {}, "mediaRoles": {}}}
    )
    state = await client.get_state()
    assert state.power is PowerState.NETWORK_STANDBY
    assert not state.is_on
    assert state.playback is PlaybackState.STOPPED
    assert state.current is None
    assert state.position_ms is None


async def test_inputs(client: AtollClient) -> None:
    """Physical inputs come back as playable MediaItem instances."""
    inputs = await client.get_inputs()
    assert [item.title for item in inputs] == ["Optique 1"]
    assert inputs[0].playable
    assert inputs[0].service_id == "optical1"


async def test_browse_root_hides_settings(client: AtollClient) -> None:
    """Browsing the root hides settings by default and includes them on opt-in."""
    root = await client.browse()
    titles = [child.title for child in root.children]
    assert "Deezer" in titles
    assert "Paramètres" not in titles
    assert all(child.browsable for child in root.children)
    with_settings = await client.browse(include_settings=True)
    assert "Paramètres" in [child.title for child in with_settings.children]


async def test_browse_follows_redirect(client: AtollClient) -> None:
    """Airable redirects are followed transparently."""
    node = await client.browse("ui:/airable_deezer")
    assert node.path == f"{AIRABLE_ROOT}/deezer"
    assert not node.interactive
    assert "Top Écoutes" in [child.title for child in node.children]
    assert any(child.kind is ItemKind.ACTION for child in node.children)


async def test_browse_login_form_is_interactive(client: AtollClient) -> None:
    """Services that redirect to a login form are marked interactive."""
    node = await client.browse("ui:/airable_qobuz")
    assert node.interactive
    assert not any(child.playable or child.browsable for child in node.children)


async def test_browse_fills_window_when_device_caps_pages(client: AtollClient) -> None:
    """Paginated containers are fetched across pages up to the requested limit."""
    node = await client.browse(f"{AIRABLE_ROOT}/deezer/charts/tracks", limit=50)
    assert len(node.children) == 6
    assert node.total == 6
    assert not node.has_more
    assert node.next_start is None
    assert all(child.playable for child in node.children)
    assert node.children[0].artist
    assert node.children[0].icon


async def test_browse_windows(client: AtollClient) -> None:
    """Windowed browsing exposes next_start and non-overlapping slices."""
    path = f"{AIRABLE_ROOT}/deezer/charts/tracks"
    first = await client.browse(path, limit=3)
    assert len(first.children) == 3
    assert first.has_more
    assert first.next_start == 3
    second = await client.browse(path, start=first.next_start, limit=3)
    assert len(second.children) == 3
    assert not second.has_more
    assert {child.path for child in first.children}.isdisjoint({child.path for child in second.children})


async def test_browse_default_limit_is_small() -> None:
    """Default browse window stays bounded."""
    assert DEFAULT_BROWSE_LIMIT == 50


async def test_browse_all_reports_truncation(client: AtollClient) -> None:
    """browse_all stops at max_items and flags has_more when truncated."""
    node = await client.browse_all(f"{AIRABLE_ROOT}/deezer/charts/tracks", max_items=4)
    assert len(node.children) == 4
    assert node.has_more


async def test_browse_redirect_loop(client: AtollClient, device: FakeDevice) -> None:
    """Redirect loops raise AtollError."""
    device.state_override["loop:a"] = '{"rowsRedirect":"loop:b","rows":[]}'
    device.state_override["loop:b"] = '{"rowsRedirect":"loop:a","rows":[]}'
    with pytest.raises(AtollError, match="Too many redirects"):
        await client.browse("loop:a")


async def test_browse_rejects_bad_window(client: AtollClient) -> None:
    """Invalid start or limit raises ValueError."""
    with pytest.raises(ValueError, match="limit"):
        await client.browse(limit=0)
    with pytest.raises(ValueError, match="start"):
        await client.browse(start=-1)


async def test_play_sends_item_as_media_roles(client: AtollClient, device: FakeDevice) -> None:
    """play() sends the untouched raw row under mediaRoles."""
    item = (await client.get_inputs())[0]
    await client.play(item)
    path, role, value = device.writes[-1]
    assert (path, role) == ("player:player/control", "activate")
    assert value == {"control": "play", "mediaRoles": item.raw}


async def test_play_rejects_container(client: AtollClient) -> None:
    """play() refuses non-playable container items."""
    root = await client.browse()
    with pytest.raises(ValueError, match="not playable"):
        await client.play(root.children[0])


async def test_volume_max_volume_and_mute(client: AtollClient, device: FakeDevice) -> None:
    """Volume, hardware max volume, and mute read/write the expected StreamSDK nodes."""
    assert await client.get_max_volume() == 60
    await client.set_volume(20)
    await client.set_max_volume(55)
    await client.set_mute(True)
    assert device.writes[0] == ("player:volume", "value", {"type": "i32_", "i32_": 20})
    assert device.writes[1] == ("settings:/atoll/maxVolume", "value", {"type": "i32_", "i32_": 55})
    assert device.writes[2] == ("settings:/mediaPlayer/mute", "value", {"type": "bool_", "bool_": True})
    with pytest.raises(ValueError, match="between"):
        await client.set_volume(101)
    with pytest.raises(ValueError, match="between"):
        await client.set_max_volume(101)


async def test_max_volume_returns_none_when_unsupported(client: AtollClient, device: FakeDevice) -> None:
    """get_max_volume() returns None when the device does not expose the node."""
    del device.routes[("getData", "settings:/atoll/maxVolume", None)]
    assert await client.get_max_volume() is None


async def test_power_off(client: AtollClient, device: FakeDevice) -> None:
    """power_off() activates goNetworkStandby."""
    await client.power_off()
    assert device.writes[-1][0] == "powermanager:goNetworkStandby"


async def test_pause_is_a_toggle_guarded_by_state(client: AtollClient, device: FakeDevice) -> None:
    """pause() and resume() check current playback state before sending the toggle."""
    await client.resume()  # playing: nothing to resume
    assert device.writes == []
    await client.pause()
    assert device.writes == [("player:player/control", "activate", {"control": "pause"})]
    device.state_override["player:player/data"] = json.dumps({"value": {"state": "paused", "trackRoles": {}}})
    await client.resume()
    assert len(device.writes) == 2
    await client.pause()  # already paused
    assert len(device.writes) == 2


@pytest.mark.parametrize(
    "path",
    [
        "airable:logout:deezer:x",
        "spotify:/ui/logout",
        "powermanager:goReboot",
        "powermanager:goOffline",
        "settings:/fwupdate/x",
    ],
)
async def test_unsafe_paths_refused(client: AtollClient, path: str) -> None:
    """Destructive paths are rejected before any HTTP call."""
    with pytest.raises(AtollUnsafeOperationError):
        await client.set_data(path, "activate", {})


async def test_api_error(client: AtollClient) -> None:
    """Device error payloads raise AtollApiError."""
    with pytest.raises(AtollApiError, match="does not exist"):
        await client.get_data("playlists:")


async def test_item_from_row_roundtrip() -> None:
    """MediaItem.from_row preserves raw payload and extracts metadata."""
    row = {
        "type": "audio",
        "title": "T",
        "path": "p",
        "mediaData": {"metaData": {"artist": "A", "albumCoverUri": "u"}},
    }
    item = MediaItem.from_row(row)
    assert (item.artist, item.icon, item.playable, item.browsable) == ("A", "u", True, False)
    assert item.raw is row


async def test_hostname_is_resolved_to_ip(server: TestServer, device: FakeDevice) -> None:
    """Hostnames are resolved to IPv4 addresses before sending the Host header."""
    assert server.port is not None
    async with AtollClient("localhost", server.port) as api_client:
        assert await api_client.get_power_state() is PowerState.ONLINE
        assert device.last_host == "127.0.0.1"


async def test_connection_error(socket_enabled: None) -> None:
    """Closed ports raise AtollConnectionError."""
    srv = TestServer(web.Application(), host="127.0.0.1")
    await srv.start_server()
    port = srv.port
    await srv.close()
    assert port is not None
    async with AtollClient("127.0.0.1", port, timeout=2) as api_client:
        with pytest.raises(AtollConnectionError):
            await api_client.get_power_state()


async def test_dns_failure() -> None:
    """Unresolvable hostnames raise AtollConnectionError."""
    async with AtollClient("nope.invalid") as api_client:
        with (
            patch("asyncio.BaseEventLoop.getaddrinfo", new=AsyncMock(side_effect=OSError("nxdomain"))),
            pytest.raises(AtollConnectionError, match="resolve"),
        ):
            await api_client.get_power_state()


async def test_hostname_403_without_resolution(server: TestServer) -> None:
    """The fake device enforces the same 403-on-hostname check as real hardware."""
    async with (
        aiohttp.ClientSession() as session,
        session.get(f"http://localhost:{server.port}/api/getData?path=x") as response,
    ):
        assert response.status == 403


async def test_get_hardware_settings(client: AtollClient) -> None:
    """Batched getRows('ui:/settings') parses only the hardware settings exposed by the model."""
    settings = await client.get_hardware_settings()
    assert settings == HardwareSettings(max_volume=60, audio_balance=None, softvol=False)


async def test_get_hardware_settings_with_audio_balance(client: AtollClient, device: FakeDevice) -> None:
    """Models whose ui:/settings exposes settings:/atoll/audioBalance populate audio_balance."""
    device.state_override["ui:/settings"] = json.dumps(
        {
            "rowsCount": 3,
            "rows": [
                {
                    "type": "value",
                    "path": "settings:/atoll/maxVolume",
                    "value": {"type": "i32_", "i32_": 60},
                },
                {
                    "type": "value",
                    "path": "settings:/atoll/audioBalance",
                    "value": {"type": "i32_", "i32_": -2},
                },
                {
                    "type": "value",
                    "path": "settings:/atoll/softvol",
                    "value": {"type": "bool_", "bool_": True},
                },
            ],
        }
    )
    settings = await client.get_hardware_settings()
    assert settings == HardwareSettings(max_volume=60, audio_balance=-2, softvol=True)


async def test_get_hardware_settings_unsupported(client: AtollClient, device: FakeDevice) -> None:
    """Devices without ui:/settings degrade gracefully to an empty HardwareSettings."""
    device.routes.pop(("getRows", "ui:/settings", None))
    assert await client.get_hardware_settings() == HardwareSettings()


async def test_get_menu_entries_containers(client: AtollClient) -> None:
    """Container rows under settings:/atoll/menuEntries resolve each child enabled flag."""
    entries = await client.get_menu_entries()
    assert entries == {"coaxial1": True, "line1": False, "optical1": True}


async def test_get_menu_entries_flat_rows(client: AtollClient, device: FakeDevice) -> None:
    """Flat .../enabled rows under settings:/atoll/menuEntries are parsed without extra calls."""
    device.state_override["settings:/atoll/menuEntries"] = json.dumps(
        {
            "rowsCount": 2,
            "rows": [
                {
                    "type": "value",
                    "path": "settings:/atoll/menuEntries/optical1/enabled",
                    "value": {"type": "bool_", "bool_": True},
                },
                {
                    "type": "value",
                    "path": "settings:/atoll/menuEntries/line2/enabled",
                    "value": {"type": "bool_", "bool_": False},
                },
            ],
        }
    )
    assert await client.get_menu_entries() == {"optical1": True, "line2": False}


async def test_get_menu_entries_unsupported(client: AtollClient, device: FakeDevice) -> None:
    """Devices without settings:/atoll/menuEntries return an empty dict."""
    device.routes.pop(("getRows", "settings:/atoll/menuEntries", None))
    assert await client.get_menu_entries() == {}


async def test_hardware_settings_writes_and_validation(client: AtollClient, device: FakeDevice) -> None:
    """Audio balance, softvol, and menu entry writes validate bounds and send typed payloads."""
    await client.set_audio_balance(4)
    await client.set_softvol(False)
    await client.set_menu_entry_enabled("optical1", False)

    assert device.writes == [
        ("settings:/atoll/audioBalance", "value", {"type": "i32_", "i32_": 4}),
        ("settings:/atoll/softvol", "value", {"type": "bool_", "bool_": False}),
        ("settings:/atoll/menuEntries/optical1/enabled", "value", {"type": "bool_", "bool_": False}),
    ]

    with pytest.raises(ValueError, match="audio balance"):
        await client.set_audio_balance(10)
    with pytest.raises(ValueError, match="audio balance"):
        await client.set_audio_balance(-10)
    with pytest.raises(ValueError, match="Invalid menu entry"):
        await client.set_menu_entry_enabled("../bad", True)
