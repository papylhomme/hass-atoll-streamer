"""Tests for the atoll_streamer coordinator."""

from datetime import timedelta
import logging
from unittest.mock import AsyncMock

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant.common import MockConfigEntry, async_fire_time_changed

from custom_components.atoll_streamer.api import AtollApiError, AtollConnectionError
from custom_components.atoll_streamer.const import LOGGER
from custom_components.atoll_streamer.coordinator.base import UPDATE_INTERVAL
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant

ENTITY_ID = "media_player.sda200_salon"


async def _tick(hass: HomeAssistant, freezer: FrozenDateTimeFactory, delta: timedelta) -> None:
    freezer.tick(delta)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_unreachable_device_is_logged_as_information(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A device that does not answer makes entities unavailable without an error in the log."""
    mock_client.get_state.side_effect = AtollConnectionError("timeout")

    with caplog.at_level(logging.INFO, logger=LOGGER.name):
        await _tick(hass, freezer, UPDATE_INTERVAL + timedelta(seconds=1))

    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.state == STATE_UNAVAILABLE
    records = [record for record in caplog.records if record.name == LOGGER.name]
    assert [record.getMessage() for record in records if record.levelno >= logging.WARNING] == []
    assert any(record.levelno == logging.INFO and "is unavailable" in record.getMessage() for record in records)


async def test_api_error_marks_entity_unavailable(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    init_integration: MockConfigEntry,
    mock_client: AsyncMock,
) -> None:
    """An API error from the streamer marks the entity unavailable until the next good poll."""
    mock_client.get_state.side_effect = AtollApiError("bad response")
    await _tick(hass, freezer, UPDATE_INTERVAL + timedelta(seconds=1))

    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.state == STATE_UNAVAILABLE
