"""Shared fixtures for the atoll_streamer tests."""

from collections.abc import Generator
import logging
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.atoll_streamer.api import (
    DeviceInfo,
    HardwareSettings,
    ItemKind,
    MediaItem,
    PlaybackState,
    PlayerState,
    PowerState,
)
from custom_components.atoll_streamer.const import DEFAULT_PORT, DOMAIN
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant

MOCK_HOST = "192.168.2.50"
MOCK_SERIAL = "2117000579"
MOCK_MAC = "aa:bb:cc:dd:ee:ff"

MOCK_DEVICE_INFO = DeviceInfo(
    name="SDA200 Salon",
    manufacturer="ATOLL Electronique",
    model="SDA200",
    serial_number=MOCK_SERIAL,
    mac_address=MOCK_MAC,
    firmware="1.5.2",
)

MOCK_INPUTS: list[MediaItem] = [
    MediaItem(
        kind=ItemKind.AUDIO,
        title="Optical 1",
        path="localIn:optical1",
        raw={"type": "audio", "title": "Optical 1", "path": "localIn:optical1"},
    ),
    MediaItem(
        kind=ItemKind.AUDIO,
        title="Coaxial 1",
        path="localIn:coaxial1",
        raw={"type": "audio", "title": "Coaxial 1", "path": "localIn:coaxial1"},
    ),
]

MOCK_PLAYER_STATE = PlayerState(
    power=PowerState.ONLINE,
    playback=PlaybackState.PLAYING,
    volume=25,
    muted=False,
    current=MOCK_INPUTS[0],
    duration_ms=240_000,
    position_ms=60_000,
)

MOCK_HARDWARE_SETTINGS = HardwareSettings(
    max_volume=60,
    audio_balance=-2,
    softvol=True,
)

MOCK_MENU_ENTRIES: dict[str, bool] = {
    "coaxial1": True,
    "line1": False,
    "optical1": True,
}


@pytest.fixture(autouse=True)
def fail_on_deprecation_report(caplog: pytest.LogCaptureFixture) -> Generator[None]:
    """Fail a test when Home Assistant logs a deprecation this integration caused."""
    yield
    reports = [
        message
        for record in [*caplog.get_records("setup"), *caplog.get_records("call")]
        if record.levelno >= logging.WARNING
        and DOMAIN in (message := record.getMessage())
        and message.startswith(("Detected that custom integration", "The deprecated"))
    ]
    assert not reports, "\n".join(reports)


@pytest.fixture
def mock_client() -> Generator[AsyncMock]:
    """Patch AtollClient across the integration and config flow."""
    client = AsyncMock()
    client.get_device_info.return_value = MOCK_DEVICE_INFO
    client.get_state.return_value = MOCK_PLAYER_STATE
    client.get_inputs.return_value = list(MOCK_INPUTS)
    client.get_max_volume.return_value = 60
    client.get_hardware_settings.return_value = MOCK_HARDWARE_SETTINGS
    client.get_menu_entries.return_value = dict(MOCK_MENU_ENTRIES)
    with (
        patch("custom_components.atoll_streamer.AtollClient", return_value=client),
        patch(
            "custom_components.atoll_streamer.config_flow_handler.config_flow.AtollClient",
            return_value=client,
        ),
    ):
        yield client


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """Return a config entry for this integration."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="SDA200 Salon",
        unique_id=MOCK_SERIAL,
        data={CONF_HOST: MOCK_HOST, CONF_PORT: DEFAULT_PORT},
    )


@pytest.fixture
async def init_integration(
    hass: HomeAssistant,
    mock_client: AsyncMock,
    config_entry: MockConfigEntry,
) -> MockConfigEntry:
    """
    Set up the integration from a config entry.

    Returns:
        The config entry, now loaded.

    """
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry
