"""The window sensor of a room."""

from custom_components.lueftassistent.entity import LueftassistentEntity
from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)

ENTITY_DESCRIPTIONS: tuple[BinarySensorEntityDescription, ...] = (
    BinarySensorEntityDescription(
        key="window_open",
        translation_key="window_open",
        device_class=BinarySensorDeviceClass.WINDOW,
    ),
)


class LueftassistentWindowSensor(BinarySensorEntity, LueftassistentEntity):
    """On while at least one window contact of the room is open, or, without contacts, while ventilating."""

    @property
    def is_on(self) -> bool:
        """Return whether a window of the room counts as open."""
        return self.coordinator.data.window_open
