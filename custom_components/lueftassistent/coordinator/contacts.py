"""Watch the window contacts: one that stays unavailable for an hour becomes a repair issue (specification 3.2)."""

from datetime import datetime, timedelta
from functools import partial
from typing import TYPE_CHECKING

from custom_components.lueftassistent.const import CONF_WINDOW_CONTACTS, DOMAIN, SUBENTRY_TYPE_ROOM
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_track_point_in_utc_time, async_track_state_change_event
from homeassistant.util import dt as dt_util

if TYPE_CHECKING:
    from custom_components.lueftassistent.coordinator.store import StateStore
    from custom_components.lueftassistent.data import LueftassistentConfigEntry
    from homeassistant.core import HomeAssistant

UNAVAILABLE_FOR = timedelta(hours=1)
ISSUE_PREFIX = "contact_unavailable_"


class ContactWatch:
    """Remember since when each window contact is unavailable, and raise an issue after an hour."""

    def __init__(self, hass: HomeAssistant, entry: LueftassistentConfigEntry, state: StateStore) -> None:
        """Collect the contacts of all rooms."""
        self._hass = hass
        self._state = state
        self._rooms: dict[str, list[str]] = {}
        for subentry in entry.subentries.values():
            if subentry.subentry_type == SUBENTRY_TYPE_ROOM:
                for entity_id in subentry.data.get(CONF_WINDOW_CONTACTS, []):
                    self._rooms.setdefault(entity_id, []).append(subentry.title)
        self._timers: dict[str, CALLBACK_TYPE] = {}

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """
        Check every contact now and whenever one changes.

        Returns:
            The callback that stops watching.

        """
        for entity_id in set(self._state.unavailable) - set(self._rooms):
            self._recover(entity_id)
        stop = async_track_state_change_event(self._hass, sorted(self._rooms), self._changed)
        for entity_id in self._rooms:
            self._check(entity_id, dt_util.utcnow())

        @callback
        def _stop() -> None:
            stop()
            for cancel in self._timers.values():
                cancel()
            self._timers.clear()

        return _stop

    @callback
    def _changed(self, event: Event[EventStateChangedData]) -> None:
        self._check(event.data["entity_id"], dt_util.utcnow())

    @callback
    def _check(self, entity_id: str, now: datetime) -> None:
        state = self._hass.states.get(entity_id)
        if state is not None and state.state not in {STATE_UNAVAILABLE, STATE_UNKNOWN}:
            self._recover(entity_id)
            return
        since = dt_util.parse_datetime(self._state.unavailable.get(entity_id, ""))
        if since is None:
            since = now
            self._state.unavailable[entity_id] = now.isoformat()
            self._state.save()
        if now >= since + UNAVAILABLE_FOR:
            self._raise(entity_id, state.name if state else entity_id)
        elif entity_id not in self._timers:
            self._timers[entity_id] = async_track_point_in_utc_time(
                self._hass, partial(self._due, entity_id), since + UNAVAILABLE_FOR
            )

    @callback
    def _due(self, entity_id: str, now: datetime) -> None:
        self._timers.pop(entity_id, None)
        self._check(entity_id, now)

    def _raise(self, entity_id: str, name: str) -> None:
        ir.async_create_issue(
            self._hass,
            DOMAIN,
            f"{ISSUE_PREFIX}{entity_id}",
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="contact_unavailable",
            translation_placeholders={"room": ", ".join(self._rooms.get(entity_id, [])), "contact": name},
        )

    def _recover(self, entity_id: str) -> None:
        if cancel := self._timers.pop(entity_id, None):
            cancel()
        if self._state.unavailable.pop(entity_id, None) is not None:
            self._state.save()
        ir.async_delete_issue(self._hass, DOMAIN, f"{ISSUE_PREFIX}{entity_id}")
