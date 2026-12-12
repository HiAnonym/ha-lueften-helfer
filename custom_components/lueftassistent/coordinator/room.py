"""Coordinator of one room: the state the room's entities share, pushed on change rather than polled."""

from dataclasses import dataclass
from datetime import datetime, timedelta
import math
from typing import TYPE_CHECKING

from custom_components.lueftassistent.const import (
    CONF_ADAPT_TO_OUTDOOR,
    CONF_MAX_DURATION,
    CONF_MIN_DURATION,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_WINDOW_CONTACTS,
    DOMAIN,
    LOGGER,
    Status,
)
from custom_components.lueftassistent.data import house_settings
from custom_components.lueftassistent.utils.duration import recommended_minutes
from homeassistant.const import ATTR_UNIT_OF_MEASUREMENT, STATE_ON, UnitOfTemperature
from homeassistant.core import CALLBACK_TYPE, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import TemperatureConverter

if TYPE_CHECKING:
    from custom_components.lueftassistent.data import LueftassistentConfigEntry
    from homeassistant.config_entries import ConfigSubentry
    from homeassistant.core import HomeAssistant

TICK_INTERVAL = timedelta(seconds=30)


@dataclass(frozen=True, slots=True)
class RoomData:
    """What the entities of a room read."""

    status: Status
    ventilating: bool
    window_open: bool
    recommended_minutes: int
    ends_at: datetime | None = None
    remaining: timedelta | None = None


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
        self.contacts: list[str] = list(subentry.data.get(CONF_WINDOW_CONTACTS, []))
        self._outdoor_entity: str | None = house_settings(config_entry).get(CONF_OUTDOOR_TEMPERATURE)
        self._ventilating = False
        self._airing_since: datetime | None = None
        self._stop_tick: CALLBACK_TYPE | None = None

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """
        Recompute the room whenever a window contact or the outdoor temperature changes.

        Returns:
            The callback that stops listening and the timer.

        """
        watched = [*self.contacts]
        if self._outdoor_entity is not None:
            watched.append(self._outdoor_entity)
        stop_listening = async_track_state_change_event(self.hass, watched, self._handle_trigger) if watched else None

        @callback
        def _stop() -> None:
            if stop_listening is not None:
                stop_listening()
            self._sync_tick(running=False)

        return _stop

    async def async_set_ventilating(self, *, ventilating: bool) -> None:
        """Start or stop the ventilation of the room."""
        self._ventilating = ventilating
        self._refresh()

    async def _async_update_data(self) -> RoomData:
        """
        Compute the room state once at setup.

        Returns:
            The current state of the room.

        """
        return self._compute()

    @callback
    def _handle_trigger(self, *_args: object) -> None:
        self._refresh()

    @callback
    def _refresh(self) -> None:
        """Recompute, and notify the entities only when something they show has changed."""
        data = self._compute()
        self._sync_tick(running=data.status is Status.AIRING)
        if data != self.data:
            self.async_set_updated_data(data)

    def _sync_tick(self, *, running: bool) -> None:
        """Recompute every 30 seconds while airing, so the remaining time counts down."""
        if running and self._stop_tick is None:
            self._stop_tick = async_track_time_interval(self.hass, self._handle_trigger, TICK_INTERVAL)
        elif not running and self._stop_tick is not None:
            self._stop_tick()
            self._stop_tick = None

    def _compute(self) -> RoomData:
        """
        Combine the switch, the contacts and the outdoor temperature into the room state.

        Without contacts the switch is the window state; a contact that is unavailable counts as closed. The end time
        is the rule-of-thumb duration after the window opened; measuring the air values refines it in a later stage.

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

        if not (self._ventilating and window_open):
            self._airing_since = None
            status = Status.WAITING_FOR_OPEN if self._ventilating else Status.IDLE
            return RoomData(status, self._ventilating, window_open, recommended)

        now = dt_util.utcnow()
        if self._airing_since is None:
            self._airing_since = now
        ends_at = self._airing_since + timedelta(minutes=recommended)
        return RoomData(
            Status.AIRING,
            True,
            True,
            recommended,
            ends_at,
            max(ends_at - now, timedelta(0)),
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
        Read the outdoor temperature in °C; an unset, unavailable or non-numeric sensor is simply unknown.

        Returns:
            The temperature in °C, or None.

        """
        if self._outdoor_entity is None or (state := self.hass.states.get(self._outdoor_entity)) is None:
            return None
        try:
            value = float(state.state)
        except ValueError:
            return None
        if not math.isfinite(value):
            return None
        unit = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT, UnitOfTemperature.CELSIUS)
        try:
            return TemperatureConverter.convert(value, unit, UnitOfTemperature.CELSIUS)
        except HomeAssistantError:
            return None
