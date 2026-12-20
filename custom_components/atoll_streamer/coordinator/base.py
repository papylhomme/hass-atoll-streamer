"""Data update coordinator for atoll_streamer."""

import asyncio
from dataclasses import dataclass, field, replace
from datetime import timedelta
import time
from typing import TYPE_CHECKING

from custom_components.atoll_streamer.api import (
    AtollClient,
    AtollConnectionError,
    AtollError,
    HardwareSettings,
    MediaItem,
    PlayerState,
    PowerState,
)
from custom_components.atoll_streamer.const import DOMAIN, LOGGER
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed, UpdateFailedUnreachable

if TYPE_CHECKING:
    from custom_components.atoll_streamer.data import AtollStreamerConfigEntry
    from homeassistant.core import HomeAssistant

UPDATE_INTERVAL = timedelta(seconds=5)

# The list of physical inputs and menu entries only change when the user edits device settings.
INPUTS_REFRESH_SECONDS = 600


@dataclass(frozen=True, slots=True)
class AtollStreamerCoordinatorData:
    """What the entities read: the player snapshot, selectable inputs, and hardware settings."""

    state: PlayerState
    inputs: tuple[MediaItem, ...]
    settings: HardwareSettings = field(default_factory=HardwareSettings)


class AtollStreamerDataUpdateCoordinator(DataUpdateCoordinator[AtollStreamerCoordinatorData]):
    """Fetch the player state once per interval and hand it to every entity."""

    config_entry: AtollStreamerConfigEntry

    def __init__(self, hass: HomeAssistant, config_entry: AtollStreamerConfigEntry) -> None:
        """Set up the coordinator for one config entry."""
        super().__init__(
            hass,
            LOGGER,
            name=DOMAIN,
            config_entry=config_entry,
            update_interval=UPDATE_INTERVAL,
            always_update=False,
        )
        self._inputs: tuple[MediaItem, ...] = ()
        self._inputs_fetched_at: float | None = None
        self._menu_entries: dict[str, bool] = {}
        self._menu_entries_fetched_at: float | None = None

    def invalidate_inputs_and_menu_entries(self) -> None:
        """Force the next refresh to re-read physical inputs and menu entry toggles."""
        self._inputs_fetched_at = None
        self._menu_entries_fetched_at = None

    async def _async_update_data(self) -> AtollStreamerCoordinatorData:
        """
        Fetch the current player state, hardware settings, and cached inputs/menu entries when due.

        Returns:
            The player snapshot with the known inputs and hardware settings.

        Raises:
            UpdateFailedUnreachable: If the device did not answer, which Home Assistant logs as information rather
                than an error.
            UpdateFailed: If the device answered with an error.

        """
        client = self.config_entry.runtime_data.client
        try:
            state, settings = await asyncio.gather(
                client.get_state(),
                client.get_hardware_settings(),
            )
            if state.power is PowerState.ONLINE and self._inputs_are_due():
                await self._async_refresh_inputs(client)
            if self._menu_entries_are_due():
                await self._async_refresh_menu_entries(client)
        except AtollConnectionError as exception:
            raise UpdateFailedUnreachable(
                translation_domain=DOMAIN,
                translation_key="update_failed",
            ) from exception
        except AtollError as exception:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
            ) from exception
        merged_settings = replace(settings, menu_entries=dict(self._menu_entries))
        return AtollStreamerCoordinatorData(state=state, inputs=self._inputs, settings=merged_settings)

    async def _async_refresh_inputs(self, client: AtollClient) -> None:
        """Fetch the physical inputs; keep the previous list when only this call fails."""
        try:
            self._inputs = tuple(item for item in await client.get_inputs() if item.playable)
        except AtollConnectionError:
            raise
        except AtollError:
            LOGGER.debug("Could not read the inputs, keeping the previous list", exc_info=True)
        else:
            self._inputs_fetched_at = time.monotonic()

    async def _async_refresh_menu_entries(self, client: AtollClient) -> None:
        """Fetch the menu entry enabled flags; keep the previous map when only this call fails."""
        try:
            self._menu_entries = await client.get_menu_entries()
        except AtollConnectionError:
            raise
        except AtollError:
            LOGGER.debug("Could not read the menu entries, keeping the previous map", exc_info=True)
        else:
            self._menu_entries_fetched_at = time.monotonic()

    def _inputs_are_due(self) -> bool:
        """
        Tell whether the list of inputs must be fetched again.

        Returns:
            True when it was never fetched or is older than INPUTS_REFRESH_SECONDS.

        """
        return self._inputs_fetched_at is None or time.monotonic() - self._inputs_fetched_at > INPUTS_REFRESH_SECONDS

    def _menu_entries_are_due(self) -> bool:
        """
        Tell whether the menu entry toggles must be fetched again.

        Returns:
            True when never fetched or older than INPUTS_REFRESH_SECONDS.

        """
        return (
            self._menu_entries_fetched_at is None
            or time.monotonic() - self._menu_entries_fetched_at > INPUTS_REFRESH_SECONDS
        )
