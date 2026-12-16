"""Tests for the atoll_streamer config flow (user, SSDP discovery and reconfigure)."""

from unittest.mock import AsyncMock, patch

from pytest_homeassistant.common import MockConfigEntry

from custom_components.atoll_streamer import async_setup_entry
from custom_components.atoll_streamer.api import AtollConnectionError, DeviceInfo
from custom_components.atoll_streamer.const import DEFAULT_PORT, DOMAIN
from homeassistant.config_entries import SOURCE_SSDP, SOURCE_USER
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.ssdp import (
    ATTR_UPNP_MANUFACTURER,
    ATTR_UPNP_MODEL_NAME,
    ATTR_UPNP_SERIAL,
    SsdpServiceInfo,
)

MOCK_HOST = "192.168.2.50"
MOCK_SERIAL = "2117000579"

SETUP_ENTRY = "custom_components.atoll_streamer.async_setup_entry"


def _ssdp_info(host: str = MOCK_HOST, serial: str = MOCK_SERIAL) -> SsdpServiceInfo:
    return SsdpServiceInfo(
        ssdp_usn=f"uuid:test-{serial}::upnp:rootdevice",
        ssdp_st="upnp:rootdevice",
        ssdp_location=f"http://{host}:16500/test.xml",
        upnp={
            ATTR_UPNP_MANUFACTURER: "ATOLL Electronique",
            ATTR_UPNP_MODEL_NAME: "SDA200",
            ATTR_UPNP_SERIAL: serial,
        },
    )


async def test_user_flow_success(hass: HomeAssistant, mock_client: AsyncMock) -> None:
    """User setup connects to the streamer and creates an entry keyed by serial number."""
    with patch(SETUP_ENTRY, return_value=True):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "user"

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_HOST: f" {MOCK_HOST} ", CONF_PORT: float(DEFAULT_PORT)},
        )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "SDA200 Salon"
    assert result["data"] == {CONF_HOST: MOCK_HOST, CONF_PORT: DEFAULT_PORT}
    assert type(result["data"][CONF_PORT]) is int
    assert result["result"].unique_id == MOCK_SERIAL


async def test_user_flow_cannot_connect(hass: HomeAssistant, mock_client: AsyncMock) -> None:
    """A connection error shows cannot_connect on the form."""
    mock_client.get_device_info.side_effect = AtollConnectionError("unreachable")

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_HOST: MOCK_HOST, CONF_PORT: DEFAULT_PORT},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_ssdp_discovery_confirm(hass: HomeAssistant, mock_client: AsyncMock) -> None:
    """SSDP discovery verifies the device and creates an entry after confirmation."""
    with patch(SETUP_ENTRY, return_value=True):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_SSDP},
            data=_ssdp_info(),
        )
        assert result["type"] is FlowResultType.FORM
        assert result["step_id"] == "discovery_confirm"

        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "SDA200 Salon"
    assert result["data"] == {CONF_HOST: MOCK_HOST, CONF_PORT: DEFAULT_PORT}
    assert result["result"].unique_id == MOCK_SERIAL


async def test_user_flow_succeeds_while_ssdp_discovery_pending(
    hass: HomeAssistant,
    mock_client: AsyncMock,
) -> None:
    """Manual setup is not blocked when SSDP already opened a pending discovery flow."""
    with patch(SETUP_ENTRY, return_value=True):
        ssdp_result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": SOURCE_SSDP},
            data=_ssdp_info(),
        )
        assert ssdp_result["type"] is FlowResultType.FORM

        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_HOST: MOCK_HOST, CONF_PORT: float(DEFAULT_PORT)},
        )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == MOCK_SERIAL


async def test_ssdp_discovery_updates_existing_host(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
) -> None:
    """When a known streamer changes IP, SSDP updates the existing entry and aborts."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_SSDP},
        data=_ssdp_info(host="192.168.2.99"),
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert init_integration.data[CONF_HOST] == "192.168.2.99"


async def test_reconfigure_reloads_once(
    init_integration: MockConfigEntry,
    hass: HomeAssistant,
) -> None:
    """Updating the host through reconfigure reloads the entry exactly once."""
    with patch(SETUP_ENTRY, wraps=async_setup_entry) as setup_entry:
        result = await init_integration.start_reconfigure_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_HOST: "192.168.2.60", CONF_PORT: 8080},
        )
        await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert init_integration.data == {CONF_HOST: "192.168.2.60", CONF_PORT: 8080}
    assert setup_entry.call_count == 1


async def test_reconfigure_rejects_different_device(
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
    hass: HomeAssistant,
) -> None:
    """Reconfigure aborts if the address points to a streamer with another serial."""
    mock_client.get_device_info.return_value = DeviceInfo(
        name="Other",
        manufacturer="ATOLL Electronique",
        model="ST200",
        serial_number="9999999999",
        mac_address="00:11:22:33:44:55",
        firmware="1.0.0",
    )

    result = await init_integration.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_HOST: "192.168.2.60", CONF_PORT: DEFAULT_PORT},
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unique_id_mismatch"
