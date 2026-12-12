"""Sensor platform for lueftassistent."""

from typing import TYPE_CHECKING

from .entity import LueftassistentSensor
from .ventilation import ENTITY_DESCRIPTIONS

# Read-only platform: the room coordinator computes the values.
PARALLEL_UPDATES = 0

if TYPE_CHECKING:
    from custom_components.lueftassistent.data import LueftassistentConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LueftassistentConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors of every room."""
    for subentry_id, coordinator in entry.runtime_data.rooms.items():
        async_add_entities(
            (LueftassistentSensor(coordinator, description) for description in ENTITY_DESCRIPTIONS),
            config_subentry_id=subentry_id,
        )
