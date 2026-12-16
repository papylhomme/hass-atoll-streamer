"""Tests for Home Assistant 2026.8 config-entry-scoped device ownership."""

from unittest.mock import AsyncMock

from pytest_homeassistant.common import MockConfigEntry

from custom_components.atoll_streamer.api import DeviceInfo
from custom_components.atoll_streamer.const import DEFAULT_PORT, DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

MOCK_SERIAL = "2117000579"


async def test_entry_owns_its_own_device(init_integration: MockConfigEntry, hass: HomeAssistant) -> None:
    """A loaded entry registers exactly one device, owned by that entry."""
    assert init_integration.state is ConfigEntryState.LOADED

    devices = dr.async_entries_for_config_entry(dr.async_get(hass), init_integration.entry_id)

    assert len(devices) == 1
    assert devices[0].config_entry_id == init_integration.entry_id
    assert devices[0].model == "SDA200"
    assert devices[0].serial_number == MOCK_SERIAL


async def test_two_entries_get_separate_devices(
    hass: HomeAssistant,
    mock_client: AsyncMock,
    init_integration: MockConfigEntry,
) -> None:
    """Two entries never share a device, and entry-scoped lookups keep them apart."""
    second_serial = "2117000999"
    mock_client.get_device_info.return_value = DeviceInfo(
        name="ST200 Bureau",
        manufacturer="ATOLL Electronique",
        model="ST200",
        serial_number=second_serial,
        mac_address="11:22:33:44:55:66",
        firmware="1.5.2",
    )
    second_entry = MockConfigEntry(
        domain=DOMAIN,
        title="ST200 Bureau",
        unique_id=second_serial,
        data={CONF_HOST: "192.168.2.51", CONF_PORT: DEFAULT_PORT},
    )
    second_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(second_entry.entry_id)
    await hass.async_block_till_done()

    device_registry = dr.async_get(hass)
    first_device = device_registry.async_get_device_by_identifier(
        (DOMAIN, MOCK_SERIAL),
        init_integration.entry_id,
    )
    second_device = device_registry.async_get_device_by_identifier(
        (DOMAIN, second_serial),
        second_entry.entry_id,
    )

    assert first_device is not None
    assert second_device is not None
    assert first_device.id != second_device.id
