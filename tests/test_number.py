"""Tests for the atoll_streamer number platform (hardware volume limit and audio balance)."""

from unittest.mock import AsyncMock

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.atoll_streamer.api import AtollApiError, HardwareSettings
from homeassistant.components.number import ATTR_VALUE, DOMAIN as NUMBER_DOMAIN, SERVICE_SET_VALUE
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

MAX_VOLUME_ENTITY_ID = "number.sda200_salon_maximum_volume"
AUDIO_BALANCE_ENTITY_ID = "number.sda200_salon_audio_balance"


async def test_max_volume_entity_state_and_set(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """The max volume number entity exposes the hardware limit and writes changes to the device."""
    state = hass.states.get(MAX_VOLUME_ENTITY_ID)
    assert state is not None
    assert state.state == "60"

    await hass.services.async_call(
        NUMBER_DOMAIN,
        SERVICE_SET_VALUE,
        {ATTR_ENTITY_ID: MAX_VOLUME_ENTITY_ID, ATTR_VALUE: 50},
        blocking=True,
    )
    mock_client.set_max_volume.assert_awaited_once_with(50)


async def test_audio_balance_entity_state_and_set(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """The audio balance number entity exposes the balance (-9..9) and writes changes."""
    state = hass.states.get(AUDIO_BALANCE_ENTITY_ID)
    assert state is not None
    assert state.state == "-2"

    await hass.services.async_call(
        NUMBER_DOMAIN,
        SERVICE_SET_VALUE,
        {ATTR_ENTITY_ID: AUDIO_BALANCE_ENTITY_ID, ATTR_VALUE: 3},
        blocking=True,
    )
    mock_client.set_audio_balance.assert_awaited_once_with(3)


async def test_max_volume_set_failure_raises_home_assistant_error(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """An AtollError when writing max volume is translated into HomeAssistantError."""
    mock_client.set_max_volume.side_effect = AtollApiError("write failed")

    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            NUMBER_DOMAIN,
            SERVICE_SET_VALUE,
            {ATTR_ENTITY_ID: MAX_VOLUME_ENTITY_ID, ATTR_VALUE: 50},
            blocking=True,
        )


async def test_audio_balance_set_failure_raises_home_assistant_error(
    hass: HomeAssistant,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """An AtollError when writing audio balance is translated into HomeAssistantError."""
    mock_client.set_audio_balance.side_effect = AtollApiError("write failed")

    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            NUMBER_DOMAIN,
            SERVICE_SET_VALUE,
            {ATTR_ENTITY_ID: AUDIO_BALANCE_ENTITY_ID, ATTR_VALUE: 2},
            blocking=True,
        )


async def test_number_entities_omitted_when_unsupported(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """No number entities are created when the device does not expose maxVolume or audioBalance."""
    mock_client.get_hardware_settings.return_value = HardwareSettings()
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get(MAX_VOLUME_ENTITY_ID) is None
    assert hass.states.get(AUDIO_BALANCE_ENTITY_ID) is None
