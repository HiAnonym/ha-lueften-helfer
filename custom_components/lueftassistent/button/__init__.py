"""Button platform for lueftassistent."""

from typing import TYPE_CHECKING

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
    """Set up the confirmation button of every room that has no window contact."""
    for subentry_id, coordinator in entry.runtime_data.rooms.items():
        if coordinator.contacts:
            continue
        async_add_entities(
            (LueftassistentWindowClosedButton(coordinator, description) for description in ENTITY_DESCRIPTIONS),
            config_subentry_id=subentry_id,
        )
