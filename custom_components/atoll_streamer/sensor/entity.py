"""Sensor entity base class and description for atoll_streamer."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from custom_components.atoll_streamer.entity import AtollStreamerEntity
from homeassistant.components.sensor import SensorEntity, SensorEntityDescription

if TYPE_CHECKING:
    from collections.abc import Callable

    from custom_components.atoll_streamer.coordinator import AtollStreamerCoordinatorData
    from homeassistant.helpers.typing import StateType


@dataclass(frozen=True, kw_only=True)
class AtollStreamerSensorEntityDescription(SensorEntityDescription, frozen_or_thawed=True):
    """Describe one sensor on an ATOLL streamer."""

    value_fn: Callable[[AtollStreamerCoordinatorData], StateType]


class AtollStreamerSensor(SensorEntity, AtollStreamerEntity):
    """Sensor entity backed by the ATOLL streamer coordinator."""

    entity_description: AtollStreamerSensorEntityDescription

    @property
    def native_value(self) -> StateType:
        """Return the current sensor value."""
        return self.entity_description.value_fn(self.coordinator.data)
