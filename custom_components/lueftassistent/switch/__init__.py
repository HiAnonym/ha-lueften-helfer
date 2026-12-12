"""Switch platform for lueftassistent."""

from typing import TYPE_CHECKING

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
    """Set up one ventilation switch per room."""
    for subentry_id, coordinator in entry.runtime_data.rooms.items():
        async_add_entities(
            (LueftassistentVentilationSwitch(coordinator, description) for description in ENTITY_DESCRIPTIONS),
            config_subentry_id=subentry_id,
        )
