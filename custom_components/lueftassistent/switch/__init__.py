"""Switch platform for lueftassistent."""

from typing import TYPE_CHECKING

from custom_components.lueftassistent.const import DOMAIN
from homeassistant.helpers import entity_registry as er

from .learning import ENTITY_DESCRIPTIONS as LEARNING_DESCRIPTIONS, LueftassistentLearnFromOpeningsSwitch
from .ventilation import ENTITY_DESCRIPTIONS, LueftassistentVentilationSwitch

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
    """Set up the ventilation switch of every room, and the learning switch of every room with a window contact."""
    entity_registry = er.async_get(hass)
    for subentry_id, coordinator in entry.runtime_data.rooms.items():
        async_add_entities(
            (LueftassistentVentilationSwitch(coordinator, description) for description in ENTITY_DESCRIPTIONS),
            config_subentry_id=subentry_id,
        )
        if not coordinator.contacts:
            for description in LEARNING_DESCRIPTIONS:
                if stale := entity_registry.async_get_entity_id("switch", DOMAIN, f"{subentry_id}_{description.key}"):
                    entity_registry.async_remove(stale)
            continue
        async_add_entities(
            (LueftassistentLearnFromOpeningsSwitch(coordinator, description) for description in LEARNING_DESCRIPTIONS),
            config_subentry_id=subentry_id,
        )
