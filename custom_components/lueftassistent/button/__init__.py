"""Button platform for lueftassistent."""

from typing import TYPE_CHECKING

from custom_components.lueftassistent.const import DOMAIN
from homeassistant.helpers import entity_registry as er

from .export import LueftassistentExportButton
from .reset_learning import ENTITY_DESCRIPTIONS as RESET_DESCRIPTIONS, LueftassistentResetLearningButton
from .window_closed import ENTITY_DESCRIPTIONS, LueftassistentWindowClosedButton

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
    """Set up the export button of the house, the reset button of every room and the confirmation button of every room without window contact."""
    async_add_entities([LueftassistentExportButton(hass, entry)])
    entity_registry = er.async_get(hass)
    for subentry_id, coordinator in entry.runtime_data.rooms.items():
        async_add_entities(
            (LueftassistentResetLearningButton(coordinator, description) for description in RESET_DESCRIPTIONS),
            config_subentry_id=subentry_id,
        )
        if coordinator.contacts:
            if stale := entity_registry.async_get_entity_id("button", DOMAIN, f"{subentry_id}_window_closed"):
                entity_registry.async_remove(stale)
            continue
        async_add_entities(
            (LueftassistentWindowClosedButton(coordinator, description) for description in ENTITY_DESCRIPTIONS),
            config_subentry_id=subentry_id,
        )
