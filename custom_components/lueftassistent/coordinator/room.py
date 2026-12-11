"""Coordinator of one room: the state the room's entities share, pushed on change rather than polled."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from custom_components.lueftassistent.const import CONF_WINDOW_CONTACTS, DOMAIN, LOGGER
from homeassistant.const import STATE_ON
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, callback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

if TYPE_CHECKING:
    from custom_components.lueftassistent.data import LueftassistentConfigEntry
    from homeassistant.config_entries import ConfigSubentry
    from homeassistant.core import HomeAssistant


@dataclass(frozen=True, slots=True)
class RoomData:
    """What the entities of a room read."""

    ventilating: bool
    window_open: bool


class RoomCoordinator(DataUpdateCoordinator[RoomData]):
    """Hold the ventilation state of one room and recompute it when a window contact changes."""

    config_entry: LueftassistentConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: LueftassistentConfigEntry,
        subentry: ConfigSubentry,
    ) -> None:
        """Set up the coordinator for one room."""
        super().__init__(
            hass,
            LOGGER,
            name=f"{DOMAIN} {subentry.title}",
            config_entry=config_entry,
            update_interval=None,
            always_update=False,
        )
        self.subentry = subentry
        self._ventilating = False

    @property
    def contacts(self) -> list[str]:
        """Return the window contact entities of the room; empty when it runs without contacts."""
        return list(self.subentry.data.get(CONF_WINDOW_CONTACTS, []))

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """
        Recompute the room whenever one of its window contacts changes.

        Returns:
            The callback that stops listening.

        """
        if not self.contacts:
            return lambda: None

        @callback
        def _contact_changed(_event: Event[EventStateChangedData]) -> None:
            self.async_set_updated_data(self._compute())

        return async_track_state_change_event(self.hass, self.contacts, _contact_changed)

    async def async_set_ventilating(self, *, ventilating: bool) -> None:
        """Start or stop the ventilation of the room."""
        self._ventilating = ventilating
        self.async_set_updated_data(self._compute())

    async def _async_update_data(self) -> RoomData:
        """
        Compute the room state once at setup.

        Returns:
            The current state of the room.

        """
        return self._compute()

    def _compute(self) -> RoomData:
        """
        Combine the switch and the contacts into the room state.

        Without contacts the switch is the window state; a contact that is unavailable counts as closed.

        Returns:
            The current state of the room.

        """
        if not self.contacts:
            return RoomData(ventilating=self._ventilating, window_open=self._ventilating)

        window_open = any(
            (state := self.hass.states.get(entity_id)) is not None and state.state == STATE_ON
            for entity_id in self.contacts
        )
        return RoomData(ventilating=self._ventilating, window_open=window_open)
