"""
Custom integration to integrate lueftassistent with Home Assistant.

For more details about this integration, please refer to:
https://github.com/HiAnonym/ha-lueften-helfer
"""

from collections.abc import Callable
from typing import TYPE_CHECKING

from homeassistant.const import Platform
from homeassistant.core import Event, callback
from homeassistant.helpers import device_registry as dr
import homeassistant.helpers.config_validation as cv

from .const import CONF_WINDOW_CONTACTS, DOMAIN, SUBENTRY_TYPE_ROOM
from .coordinator import RoomCoordinator, StateStore
from .coordinator.contacts import ContactWatch
from .coordinator.messages import ACTION_PREFIX, LIVE_SUFFIX, tag
from .coordinator.missing import MissingWatch
from .data import LueftassistentData, house_device_info, house_settings
from .service_actions import async_setup_services
from .service_actions.download import ExportDownloadView

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.typing import ConfigType

    from .data import LueftassistentConfigEntry

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CALENDAR,
    Platform.SENSOR,
    Platform.SWITCH,
]

MOBILE_APP_ACTION_EVENT = "mobile_app_notification_action"
MOBILE_APP_CLEARED_EVENT = "mobile_app_notification_cleared"

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """
    Register the actions and the download page of the export, which exist as long as the integration does.

    Returns:
        True, always.

    """
    async_setup_services(hass)
    hass.http.register_view(ExportDownloadView())
    return True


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
    entry.async_on_unload(ContactWatch(hass, entry, state).async_start())
    entry.async_on_unload(MissingWatch(hass, entry, state).async_start())
    entry.async_on_unload(hass.bus.async_listen(MOBILE_APP_ACTION_EVENT, _action_handler(hass, entry, rooms)))
    entry.async_on_unload(hass.bus.async_listen(MOBILE_APP_CLEARED_EVENT, _cleared_handler(rooms)))
    entry.async_on_unload(entry.add_update_listener(_async_apply_changes))

    dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id, **house_device_info(entry))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)


def _action_handler(
    hass: HomeAssistant, entry: LueftassistentConfigEntry, rooms: dict[str, RoomCoordinator]
) -> Callable[[Event], None]:
    """
    Build the listener for taps on a notification action.

    Returns:
        A callback that confirms the closed window of the room the tapped action belongs to.

    """

    @callback
    def _handle(event: Event) -> None:
        action = str(event.data.get("action", ""))
        if not action.startswith(ACTION_PREFIX) or (room := rooms.get(action[len(ACTION_PREFIX) :])) is None:
            return
        entry.async_create_task(hass, room.async_set_ventilating(ventilating=False), f"{DOMAIN} window closed")

    return _handle


def _cleared_handler(rooms: dict[str, RoomCoordinator]) -> Callable[[Event], None]:
    """
    Build the listener for notifications swiped away on a phone.

    Returns:
        A callback that sends the countdown of the room again when it was its countdown that was swiped away.

    """
    by_tag = {tag(room_id, LIVE_SUFFIX): room for room_id, room in rooms.items()}

    @callback
    def _handle(event: Event) -> None:
        if (room := by_tag.get(str(event.data.get("tag", "")))) is not None:
            room.async_countdown_cleared()

    return _handle


async def _async_apply_changes(hass: HomeAssistant, entry: LueftassistentConfigEntry) -> None:
    """
    Apply a change of the entry.

    Changing the settings of a room takes effect at once and leaves every run in progress alone. Adding or removing a
    room, renaming one, changing its window contacts, and the house settings need the entities set up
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
            (subentry.title, tuple(subentry.data.get(CONF_WINDOW_CONTACTS, []))) != data.rooms[subentry_id].layout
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
