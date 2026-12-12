"""
Custom integration to integrate lueftassistent with Home Assistant.

For more details about this integration, please refer to:
https://github.com/HiAnonym/ha-lueften-helfer
"""

from typing import TYPE_CHECKING

from homeassistant.const import Platform
import homeassistant.helpers.config_validation as cv

from .const import DOMAIN, SUBENTRY_TYPE_ROOM
from .coordinator import RoomCoordinator
from .data import LueftassistentData

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import LueftassistentConfigEntry

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.SENSOR,
    Platform.SWITCH,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LueftassistentConfigEntry,
) -> None:
    """Set up the house entry: one coordinator per room, then every platform."""
    rooms: dict[str, RoomCoordinator] = {}
    for subentry in entry.subentries.values():
        if subentry.subentry_type != SUBENTRY_TYPE_ROOM:
            continue
        coordinator = RoomCoordinator(hass, entry, subentry)
        await coordinator.async_config_entry_first_refresh()
        entry.async_on_unload(coordinator.async_start())
        rooms[subentry.subentry_id] = coordinator

    entry.runtime_data = LueftassistentData(rooms=rooms)
    entry.async_on_unload(entry.add_update_listener(_async_reload_on_change))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)


async def _async_reload_on_change(hass: HomeAssistant, entry: LueftassistentConfigEntry) -> None:
    """Set the entry up again after its options or a room changed."""
    hass.config_entries.async_schedule_reload(entry.entry_id)


async def async_unload_entry(
    hass: HomeAssistant,
    entry: LueftassistentConfigEntry,
) -> None:
    """Unload a config entry."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)
