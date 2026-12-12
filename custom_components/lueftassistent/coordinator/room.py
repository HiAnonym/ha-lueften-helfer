"""Coordinator of one room: the state the room's entities share, pushed on change rather than polled."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from custom_components.lueftassistent.const import (
    CONF_ADAPT_TO_OUTDOOR,
    CONF_MAX_DURATION,
    CONF_MIN_DURATION,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_WINDOW_CONTACTS,
    DOMAIN,
    LOGGER,
    STATUS_AIRING,
    STATUS_IDLE,
    STATUS_WAITING_FOR_OPEN,
)
from custom_components.lueftassistent.data import house_settings
from custom_components.lueftassistent.utils.duration import prior_remaining, recommended_minutes
from homeassistant.const import STATE_ON
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, callback
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

if TYPE_CHECKING:
    from custom_components.lueftassistent.data import LueftassistentConfigEntry
    from homeassistant.config_entries import ConfigSubentry
    from homeassistant.core import HomeAssistant

TICK_INTERVAL = timedelta(seconds=30)


@dataclass(frozen=True, slots=True)
class RoomData:
    """What the entities of a room read."""

    status: str
    ventilating: bool
    window_open: bool
    recommended_minutes: int
    ends_at: datetime | None
    remaining_minutes: float | None


class RoomCoordinator(DataUpdateCoordinator[RoomData]):
    """Hold the ventilation state of one room and recompute it when a watched entity changes."""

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
        self._airing_since: datetime | None = None
        self._stop_tick: CALLBACK_TYPE | None = None

    @property
    def contacts(self) -> list[str]:
        """Return the window contact entities of the room; empty when it runs without contacts."""
        return list(self.subentry.data.get(CONF_WINDOW_CONTACTS, []))

    @property
    def _outdoor_temperature_entity(self) -> str | None:
        return house_settings(self.config_entry).get(CONF_OUTDOOR_TEMPERATURE)

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """
        Recompute the room whenever a window contact or the outdoor temperature changes.

        Returns:
            The callback that stops listening.

        """
        watched = [*self.contacts]
        if (outdoor := self._outdoor_temperature_entity) is not None:
            watched.append(outdoor)

        @callback
        def _watched_changed(_event: Event[EventStateChangedData]) -> None:
            self._refresh()

        stop_listening = async_track_state_change_event(self.hass, watched, _watched_changed)

        @callback
        def _stop() -> None:
            stop_listening()
            self._set_tick(running=False)

        return _stop

    async def async_set_ventilating(self, *, ventilating: bool) -> None:
        """Start or stop the ventilation of the room."""
        self._ventilating = ventilating
        self._set_tick(running=ventilating)
        self._refresh()

    async def _async_update_data(self) -> RoomData:
        """
        Compute the room state once at setup.

        Returns:
            The current state of the room.

        """
        return self._compute()

    @callback
    def _refresh(self) -> None:
        self.async_set_updated_data(self._compute())

    def _set_tick(self, *, running: bool) -> None:
        """Recompute every 30 seconds while a ventilation run is in progress, so the remaining time counts down."""
        if running and self._stop_tick is None:

            @callback
            def _tick(_now: datetime) -> None:
                self._refresh()

            self._stop_tick = async_track_time_interval(self.hass, _tick, TICK_INTERVAL)
        elif not running and self._stop_tick is not None:
            self._stop_tick()
            self._stop_tick = None

    def _compute(self) -> RoomData:
        """
        Combine the switch, the contacts and the outdoor temperature into the room state.

        Without contacts the switch is the window state; a contact that is unavailable counts as closed. The
        remaining time is the rule-of-thumb duration minus the time since the window opened; measuring the air values
        refines it in a later stage.

        Returns:
            The current state of the room.

        """
        window_open = self._window_open()
        recommended = recommended_minutes(
            outdoor_temperature=self._outdoor_temperature(),
            adapt_to_outdoor=self.subentry.data.get(CONF_ADAPT_TO_OUTDOOR, True),
            min_minutes=self.subentry.data[CONF_MIN_DURATION],
            max_minutes=self.subentry.data[CONF_MAX_DURATION],
        )

        if not self._ventilating:
            self._airing_since = None
            return RoomData(STATUS_IDLE, False, window_open, recommended, None, None)

        if not window_open:
            self._airing_since = None
            return RoomData(STATUS_WAITING_FOR_OPEN, True, window_open, recommended, None, None)

        now = dt_util.utcnow()
        if self._airing_since is None:
            self._airing_since = now
        total = timedelta(minutes=recommended)
        remaining = prior_remaining(recommended=total, elapsed=now - self._airing_since)
        return RoomData(
            STATUS_AIRING,
            True,
            window_open,
            recommended,
            now + remaining,
            round(remaining.total_seconds() / 60, 1),
        )

    def _window_open(self) -> bool:
        if not self.contacts:
            return self._ventilating
        return any(
            (state := self.hass.states.get(entity_id)) is not None and state.state == STATE_ON
            for entity_id in self.contacts
        )

    def _outdoor_temperature(self) -> float | None:
        """
        Read the outdoor temperature; an unset, unavailable or non-numeric sensor is simply unknown.

        Returns:
            The temperature in °C, or None.

        """
        entity_id = self._outdoor_temperature_entity
        if entity_id is None or (state := self.hass.states.get(entity_id)) is None:
            return None
        try:
            return float(state.state)
        except ValueError:
            return None
