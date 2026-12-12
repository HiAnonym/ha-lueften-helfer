"""
Custom integration to integrate lueftassistent with Home Assistant.

For more details about this integration, please refer to:
https://github.com/HiAnonym/ha-lueften-helfer
"""

from typing import TYPE_CHECKING

from homeassistant.const import Platform
import homeassistant.helpers.config_validation as cv

from .const import CONF_WINDOW_CONTACTS, DOMAIN, SUBENTRY_TYPE_ROOM
from .coordinator import RoomCoordinator, StateStore
from .data import LueftassistentData, house_settings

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
    """Set up the house entry: restore the stored state, one coordinator per room, then every platform."""
    state = StateStore(hass)
    await state.async_load()
    room_subentries = {
        subentry_id: subentry
        for subentry_id, subentry in entry.subentries.items()
        if subentry.subentry_type == SUBENTRY_TYPE_ROOM
    }
    state.prune(set(room_subentries))

    rooms: dict[str, RoomCoordinator] = {}
    for subentry_id, subentry in room_subentries.items():
        coordinator = RoomCoordinator(hass, entry, subentry, state)
        await coordinator.async_config_entry_first_refresh()
        rooms[subentry_id] = coordinator

    entry.runtime_data = LueftassistentData(rooms=rooms, state=state, house=dict(house_settings(entry)))
    for coordinator in rooms.values():
        entry.async_on_unload(coordinator.async_start())
    entry.async_on_unload(entry.add_update_listener(_async_apply_changes))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)


async def _async_apply_changes(hass: HomeAssistant, entry: LueftassistentConfigEntry) -> None:
    """
    Apply a change of the entry.

    Changing the settings of a room takes effect at once and leaves every run in progress alone. Adding or removing a
    room, renaming one, adding or removing its last window contact, and the house settings need the entities set up
    again; the stored state brings a run back after that.
    """
    data = entry.runtime_data
    rooms = {
        subentry_id: subentry
        for subentry_id, subentry in entry.subentries.items()
        if subentry.subentry_type == SUBENTRY_TYPE_ROOM
    }
    structural = (
        set(rooms) != set(data.rooms)
        or dict(house_settings(entry)) != data.house
        or any(
            (subentry.title, bool(subentry.data.get(CONF_WINDOW_CONTACTS))) != data.rooms[subentry_id].layout
            for subentry_id, subentry in rooms.items()
        )
    )
    if structural:
        await data.state.async_flush()
        hass.config_entries.async_schedule_reload(entry.entry_id)
        return
    for subentry_id, subentry in rooms.items():
        data.rooms[subentry_id].async_update_subentry(subentry)


async def async_unload_entry(
    hass: HomeAssistant,
    entry: LueftassistentConfigEntry,
) -> None:
    """Unload a config entry and write the state of the rooms."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)
    await entry.runtime_data.state.async_flush()
