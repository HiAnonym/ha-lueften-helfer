"""Sensor entity for lueftassistent."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from custom_components.lueftassistent.coordinator import RoomData
from custom_components.lueftassistent.entity import LueftassistentEntity
from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.helpers.typing import StateType


@dataclass(frozen=True, kw_only=True)
class LueftassistentSensorEntityDescription(SensorEntityDescription):
    """Describes a sensor and how to read it from the room's data."""

    value_fn: Callable[[RoomData], StateType | datetime]


class LueftassistentSensor(SensorEntity, LueftassistentEntity):
    """Sensor backed by one value of the room's data."""

    entity_description: LueftassistentSensorEntityDescription

    @property
    def native_value(self) -> StateType | datetime:
        """Return the value read from the room's data."""
        return self.entity_description.value_fn(self.coordinator.data)
