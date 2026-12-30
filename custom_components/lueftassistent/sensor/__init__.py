"""Sensor platform for lueftassistent."""

from typing import TYPE_CHECKING

from custom_components.lueftassistent.const import DOMAIN
from homeassistant.helpers import entity_registry as er

from .entity import LueftassistentSensor
from .opening import OPENING_DESCRIPTIONS
from .ventilation import ENTITY_DESCRIPTIONS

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
    """Set up the sensors of every room, and the count of openings without a start for every room with a window contact."""
    entity_registry = er.async_get(hass)
    for subentry_id, coordinator in entry.runtime_data.rooms.items():
        async_add_entities(
            (LueftassistentSensor(coordinator, description) for description in ENTITY_DESCRIPTIONS),
            config_subentry_id=subentry_id,
        )
        if not coordinator.contacts:
            for description in OPENING_DESCRIPTIONS:
                if stale := entity_registry.async_get_entity_id("sensor", DOMAIN, f"{subentry_id}_{description.key}"):
                    entity_registry.async_remove(stale)
            continue
        async_add_entities(
            (LueftassistentSensor(coordinator, description) for description in OPENING_DESCRIPTIONS),
            config_subentry_id=subentry_id,
        )
