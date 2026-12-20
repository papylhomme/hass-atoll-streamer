"""Tests for the atoll_streamer switch platform (softvol and per-input enable switches)."""

from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.atoll_streamer.api import AtollApiError, HardwareSettings
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import ATTR_ENTITY_ID, SERVICE_TURN_OFF, SERVICE_TURN_ON, STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

SOFTVOL_ENTITY_ID = "switch.sda200_salon_digital_output_volume"
OPTICAL1_ENTITY_ID = "switch.sda200_salon_optical_1_input"
LINE1_ENTITY_ID = "switch.sda200_salon_line_1_input"


async def test_softvol_switch_state_and_toggle(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """The softvol switch exposes digital output volume control and writes toggles."""
    state = hass.states.get(SOFTVOL_ENTITY_ID)
    assert state is not None
    assert state.state == STATE_ON

    await hass.services.async_call(
        SWITCH_DOMAIN,
        SERVICE_TURN_OFF,
        {ATTR_ENTITY_ID: SOFTVOL_ENTITY_ID},
        blocking=True,
    )
    mock_client.set_softvol.assert_awaited_once_with(False)

    await hass.services.async_call(
        SWITCH_DOMAIN,
        SERVICE_TURN_ON,
        {ATTR_ENTITY_ID: SOFTVOL_ENTITY_ID},
        blocking=True,
    )
    mock_client.set_softvol.assert_awaited_with(True)


async def test_softvol_failure_raises_home_assistant_error(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """An AtollError when toggling softvol is translated into HomeAssistantError."""
    mock_client.set_softvol.side_effect = AtollApiError("write failed")

    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            SWITCH_DOMAIN,
            SERVICE_TURN_OFF,
            {ATTR_ENTITY_ID: SOFTVOL_ENTITY_ID},
            blocking=True,
        )


async def test_input_enabled_switches_disabled_by_default(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    init_integration: MockConfigEntry,
) -> None:
    """Per-input switches are registered disabled by default so the device page stays clean."""
    entry = entity_registry.async_get(OPTICAL1_ENTITY_ID)
    assert entry is not None
    assert entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert hass.states.get(OPTICAL1_ENTITY_ID) is None


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_input_enabled_switch_toggle_refreshes_inputs_and_menu_entries(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """Toggling an input switch writes the node and invalidates cached inputs and menu entries."""
    optical_state = hass.states.get(OPTICAL1_ENTITY_ID)
    line_state = hass.states.get(LINE1_ENTITY_ID)
    assert optical_state is not None
    assert optical_state.state == STATE_ON
    assert line_state is not None
    assert line_state.state == STATE_OFF

    initial_inputs_calls = mock_client.get_inputs.await_count
    initial_menu_calls = mock_client.get_menu_entries.await_count

    await hass.services.async_call(
        SWITCH_DOMAIN,
        SERVICE_TURN_OFF,
        {ATTR_ENTITY_ID: OPTICAL1_ENTITY_ID},
        blocking=True,
    )

    mock_client.set_menu_entry_enabled.assert_awaited_once_with("optical1", False)
    assert mock_client.get_inputs.await_count == initial_inputs_calls + 1
    assert mock_client.get_menu_entries.await_count == initial_menu_calls + 1


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_input_enabled_switch_failure_raises_home_assistant_error(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """An AtollError when toggling an input switch is translated into HomeAssistantError."""
    mock_client.set_menu_entry_enabled.side_effect = AtollApiError("write failed")

    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            SWITCH_DOMAIN,
            SERVICE_TURN_ON,
            {ATTR_ENTITY_ID: LINE1_ENTITY_ID},
            blocking=True,
        )


async def test_switches_omitted_when_unsupported(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    config_entry: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """No switch entities are created when softvol and menuEntries are absent."""
    mock_client.get_hardware_settings.return_value = HardwareSettings()
    mock_client.get_menu_entries.return_value = {}
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get(SOFTVOL_ENTITY_ID) is None
    assert entity_registry.async_get(OPTICAL1_ENTITY_ID) is None
