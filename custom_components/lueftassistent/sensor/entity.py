"""Sensor entity for lueftassistent."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from custom_components.lueftassistent.coordinator import RoomData
from custom_components.lueftassistent.entity import LueftassistentEntity
from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.helpers.typing import StateType


@dataclass(frozen=True, kw_only=True)
class LueftassistentSensorEntityDescription(SensorEntityDescription):
    """Describes a sensor and how to read it from the room's data."""

    value_fn: Callable[[RoomData], StateType | datetime]
    attributes_fn: Callable[[RoomData], dict[str, Any]] | None = None


class LueftassistentSensor(SensorEntity, LueftassistentEntity):
    """Sensor backed by one value of the room's data."""

    entity_description: LueftassistentSensorEntityDescription

    @property
    def native_value(self) -> StateType | datetime:
        """Return the value read from the room's data."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the extra attributes of the sensor, when its description defines any."""
        if self.entity_description.attributes_fn is None:
            return None
        return self.entity_description.attributes_fn(self.coordinator.data)
