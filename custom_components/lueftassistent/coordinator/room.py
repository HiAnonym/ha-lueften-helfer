"""Coordinator of one room: the ventilation state machine and the state its entities share (specification 5)."""

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
import math
from typing import TYPE_CHECKING, Any

from custom_components.lueftassistent.const import (
    CONF_ALARM_MIN_TEMPERATURE,
    CONF_AREA,
    CONF_CO2,
    CONF_CO2_MAX,
    CONF_HEATING_LIMIT,
    CONF_HUMIDITY,
    CONF_HUMIDITY_MAX,
    CONF_MAX_DURATION,
    CONF_MAX_OPEN_DURATION,
    CONF_MIN_OPENING,
    CONF_OBSERVATION,
    CONF_OUTDOOR_ABSOLUTE_HUMIDITY,
    CONF_OUTDOOR_RELATIVE_HUMIDITY,
    CONF_OUTDOOR_TEMPERATURE,
    CONF_PM10,
    CONF_PM10_MAX,
    CONF_PM25,
    CONF_PM25_MAX,
    CONF_PROTOCOL_COPY,
    CONF_RECORD_OPENINGS,
    CONF_ROOM_TYPE,
    CONF_START_BUFFER,
    CONF_TEMPERATURE,
    CONF_TEMPERATURE_MAX,
    CONF_TEMPERATURE_MIN,
    CONF_THERMOSTAT,
    CONF_VOC,
    CONF_VOC_MAX,
    CONF_VOLUME,
    CONF_WEATHER,
    CONF_WINDOW_CONTACTS,
    CONF_ZONE,
    DEFAULT_HEATING_LIMIT,
    DEFAULT_LEARN_FROM_OPENINGS,
    DEFAULT_MIN_OPENING,
    DEFAULT_PROTOCOL_COPY,
    DEFAULT_RECORD_OPENINGS,
    DEFAULT_START_BUFFER,
    DOMAIN,
    LOGGER,
    Status,
)
from custom_components.lueftassistent.coordinator.alerts import RoomAlerts
from custom_components.lueftassistent.coordinator.learning_state import RoomLearning
from custom_components.lueftassistent.coordinator.notifier import Notifier
from custom_components.lueftassistent.coordinator.opening import OpeningRecorder
from custom_components.lueftassistent.coordinator.protocol import build_entry, snapshot, summary
from custom_components.lueftassistent.coordinator.protocol_sink import async_append_copy, async_publish
from custom_components.lueftassistent.coordinator.run import (
    HINT_HUMIDITY_OUTDOOR,
    HINT_TEMPERATURE_OUTDOOR,
    MODE_CONTACT,
    MODE_HELPER,
    Run,
)
from custom_components.lueftassistent.coordinator.store import (
    heat_of,
    merge_entries,
    split_openings,
    trim_openings,
    trim_protocol,
)
from custom_components.lueftassistent.data import house_settings
from custom_components.lueftassistent.utils.airing import EndReason, Limits, Outdoor, Reading, assess, end_reason
from custom_components.lueftassistent.utils.duration import recommended_minutes
from custom_components.lueftassistent.utils.guard import GuardState, guard_alarms
from custom_components.lueftassistent.utils.learning import LearnedValues, expected_rate, recommended_duration_s
from custom_components.lueftassistent.utils.physics import absolute_humidity, humidity_target
from custom_components.lueftassistent.utils.protocol_format import KIND_OBSERVED, KIND_SHORT, KIND_STARTED, adopt
from homeassistant.const import ATTR_UNIT_OF_MEASUREMENT, STATE_OFF, STATE_ON, UnitOfTemperature
from homeassistant.core import CALLBACK_TYPE, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import TemperatureConverter

if TYPE_CHECKING:
    from custom_components.lueftassistent.coordinator.store import StateStore
    from custom_components.lueftassistent.data import LueftassistentConfigEntry
    from homeassistant.config_entries import ConfigSubentry
    from homeassistant.core import HomeAssistant

TICK_INTERVAL = timedelta(seconds=30)
WAIT_FOR_OPEN = timedelta(minutes=2)
WAIT_FOR_CLOSE_CONTACT = timedelta(hours=4)
WAIT_FOR_CLOSE_HELPER = timedelta(hours=6)
MAX_STEPS = 4
RESUME_GRACE = timedelta(minutes=3)

ENVIRONMENT_WEATHER_ATTRIBUTES = {
    "wind": "wind_speed",
    "boeen": "wind_gust_speed",
    "windrichtung": "wind_bearing",
    "wind_einheit": "wind_speed_unit",
    "bewoelkung": "cloud_coverage",
}


@dataclass(frozen=True, slots=True)
class RoomData:
    """What the entities of a room read."""

    status: Status
    ventilating: bool
    window_open: bool | None
    recommended_minutes: int
    ends_at: datetime | None = None
    remaining: timedelta | None = None
    open_values: tuple[str, ...] = ()
    fresh_air: bool = False
    reason: str | None = None
    hints: tuple[str, ...] = ()
    run_count: int = 0
    last_run: dict[str, Any] | None = None
    heat_last_kwh: float | None = None
    heat_total_kwh: float = 0.0
    exchange_k: float | None = None
    exchange_rate: float | None = None
    exchange_count: int = 0
    return_moisture: float = 0.0
    return_moisture_count: int = 0
    opening_count: int = 0
    short_opening_count: int = 0
    last_opening: dict[str, Any] | None = None
    learn_from_openings: bool | None = None
    exchange_started: tuple[float | None, int] = (None, 0)
    exchange_all: tuple[float | None, int] = (None, 0)


class RoomCoordinator(DataUpdateCoordinator[RoomData]):
    """Run the ventilation of one room and recompute its state when a watched entity changes."""

    config_entry: LueftassistentConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: LueftassistentConfigEntry,
        subentry: ConfigSubentry,
        state: StateStore,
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
        self.layout = self._layout_of(subentry)
        self._state = state
        self._stored = state.room(subentry.subentry_id)
        self._learning = RoomLearning(
            self._stored, subentry.data[CONF_ROOM_TYPE], subentry.data[CONF_MAX_DURATION] * 60
        )
        self._run: Run | None = None
        self._helper_open = bool(self._stored.get("helper_open", False))
        self._guard = GuardState.from_dict(self._stored["guard"])
        self._zone_count: int | None = None
        self._alerts = RoomAlerts(self, Notifier(hass, config_entry))
        self._stop_listening: CALLBACK_TYPE | None = None
        self._stop_tick: CALLBACK_TYPE | None = None
        self._resumed_at: datetime | None = None
        self._openings = OpeningRecorder(
            self._stored,
            begin=self._begin_opening,
            close=self._note_closed,
            finish=self._finish_opening,
            save=state.save,
        )
        self._restore()

    @staticmethod
    def _layout_of(subentry: ConfigSubentry) -> tuple[str, tuple[str, ...]]:
        return subentry.title, tuple(subentry.data.get(CONF_WINDOW_CONTACTS, []))

    @property
    def learned(self) -> dict[str, Any]:
        """The stored learned values of the room: both versions of k, r, their counts and the time of the last reset."""
        return self._stored["learned"]

    @property
    def contacts(self) -> list[str]:
        """The window contacts of the room; empty for a room that works without contacts."""
        return list(self.subentry.data.get(CONF_WINDOW_CONTACTS, []))

    @property
    def protocol(self) -> list[dict[str, Any]]:
        """The stored protocol entries of the room, oldest first."""
        return self._stored["protocol"]

    @property
    def openings(self) -> list[dict[str, Any]]:
        """The logged openings nobody started a run for, oldest first."""
        return self._stored["openings"]

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """
        Evaluate the room whenever a watched entity changes, and resume a run that was stored.

        Returns:
            The callback that stops listening and the timer.

        """
        self._listen()
        self._zone_count = self._zone_people()
        self._refresh()

        @callback
        def _stop() -> None:
            self._unlisten()
            self._sync_tick(running=False)

        return _stop

    @callback
    def async_update_subentry(self, subentry: ConfigSubentry) -> None:
        """Apply changed settings of the room without touching a run in progress."""
        self.subentry = subentry
        self._learning.room_type = subentry.data[CONF_ROOM_TYPE]
        self._learning.max_opening_s = subentry.data[CONF_MAX_DURATION] * 60
        self._unlisten()
        self._listen()
        self._refresh()

    @callback
    def async_countdown_cleared(self) -> None:
        """Bring the countdown back after it was swiped away, as long as the room is still being ventilated."""
        self._alerts.countdown_cleared(dt_util.utcnow())

    async def async_set_ventilating(self, *, ventilating: bool, user_id: str | None = None) -> None:
        """
        Start or stop the ventilation of the room.

        Args:
            ventilating: True to start a run, False to stop it or, without contacts, to confirm the closed window.
            user_id: The user who switched, kept to find the person to notify.

        """
        now = dt_util.utcnow()
        if ventilating:
            person = await self._person(user_id)
            self._start(now, user_id, person)
        else:
            self._stop(now)
        self._refresh()

    async def async_set_learn_from_openings(self, *, enabled: bool) -> None:
        """Choose whether the openings without a start take part in the values the room uses; both are kept."""
        self._stored["learn_from_openings"] = enabled
        self._state.save()
        self._refresh()

    async def async_relearn(self) -> None:
        """Recompute the learned values from the protocol, for example after an import added entries."""
        self._learning.relearn()
        self._state.save()
        self._refresh()

    async def async_reset_learning(self) -> None:
        """Reset the learned values to their start values; only protocol entries finished from now on count again."""
        self._learning.reset()
        self._state.save()
        self._refresh()

    @callback
    def async_import_entries(self, entries: list[dict[str, Any]]) -> int:
        """
        Add imported protocol entries to the room, skipping runs it already has.

        Args:
            entries: Entries read from a file; they are adopted to this room.

        Returns:
            How many entries were added; the learned values are recomputed from the protocol when there are any.

        """
        adopted = [adopt(entry, room=self.subentry.title, room_id=self.subentry.subentry_id) for entry in entries]
        runs, openings = split_openings(adopted)
        added = merge_entries(self._stored["protocol"], runs)
        added_openings = merge_entries(self._stored["openings"], openings, trim_openings)
        if added or added_openings:
            self._learning.relearn()
        self._stored["heat_total_kwh"] = round(
            self._stored["heat_total_kwh"] + sum(heat_of(entry) for entry in added), 4
        )
        self._state.save()
        self._refresh()
        return len(added) + len(added_openings)

    async def _async_update_data(self) -> RoomData:
        return self._compute()

    @callback
    def _handle_trigger(self, *_args: object) -> None:
        self._refresh()

    @callback
    def _refresh(self) -> None:
        """Advance the state machine, watch the windows, then notify the entities only when something changed."""
        now = dt_util.utcnow()
        self._advance(now)
        self._follow_opening(now)
        self._watch(now)
        data = self._compute()
        self._sync_tick(
            running=self._run is not None
            or self._openings.opening is not None
            or (bool(self.contacts) and self._window_open())
        )
        self._alerts.sync_countdown(self._run, data, now)
        if data != self.data:
            self.async_set_updated_data(data)

    def _listen(self) -> None:
        settings = house_settings(self.config_entry)
        watched = {
            *self.contacts,
            *(
                entity_id
                for entity_id in (
                    settings.get(CONF_OUTDOOR_TEMPERATURE),
                    settings.get(CONF_OUTDOOR_ABSOLUTE_HUMIDITY),
                    settings.get(CONF_OUTDOOR_RELATIVE_HUMIDITY),
                    settings.get(CONF_ZONE),
                    *(
                        self.subentry.data.get(key)
                        for key in (CONF_TEMPERATURE, CONF_HUMIDITY, CONF_VOC, CONF_PM25, CONF_PM10, CONF_CO2)
                    ),
                )
                if entity_id
            ),
        }
        if watched:
            self._stop_listening = async_track_state_change_event(self.hass, sorted(watched), self._handle_trigger)

    def _unlisten(self) -> None:
        if self._stop_listening is not None:
            self._stop_listening()
            self._stop_listening = None

    def _sync_tick(self, *, running: bool) -> None:
        """Recompute every 30 seconds while a run is in progress, so deadlines and the countdown are met."""
        if running and self._stop_tick is None:
            self._stop_tick = async_track_time_interval(self.hass, self._handle_trigger, TICK_INTERVAL)
        elif not running and self._stop_tick is not None:
            self._stop_tick()
            self._stop_tick = None

    def _restore(self) -> None:
        """Take over a run that was stored before a restart or a reload (specification 5.6)."""
        stored = self._stored.get("run")
        if stored is None:
            return
        run = Run.from_dict(stored)
        if run is None:
            LOGGER.warning("Dropping an unreadable stored run of %s", self.subentry.title)
            self._set_run(None)
            return
        run.continued = True
        self._run = run
        self._resumed_at = dt_util.utcnow()

    def _set_run(self, run: Run | None) -> None:
        """Keep the run and the unconfirmed-window flag, and queue them for saving."""
        self._run = run
        self._stored["run"] = None if run is None else run.to_dict()
        self._stored["helper_open"] = self._helper_open
        self._state.save()

    def _persist(self) -> None:
        self._set_run(self._run)

    async def _person(self, user_id: str | None) -> str | None:
        if user_id is None:
            return None
        user = await self.hass.auth.async_get_user(user_id)
        return None if user is None else user.name

    def _start(self, now: datetime, user_id: str | None, person: str | None) -> None:
        """Handle the switch being turned on."""
        run = self._run
        if self.contacts:
            if run is not None and run.status in {Status.WAITING_FOR_OPEN, Status.AIRING}:
                return
        elif self._helper_open and (run is None or run.status in {Status.AIRING, Status.WAITING_FOR_CLOSE}):
            return

        if run is not None:
            if run.status is Status.OBSERVING:
                self._finish(now, interrupted=True)
            else:
                self._set_run(None)

        new = Run(
            status=Status.WAITING_FOR_OPEN,
            requested_at=now,
            mode=MODE_CONTACT if self.contacts else MODE_HELPER,
            user_id=user_id,
            person=person,
        )
        if not self.contacts:
            self._helper_open = True
        opening = self._openings.take_over(now, self._start_buffer())
        if opening is not None:
            self._set_run(replace(opening, requested_at=now, user_id=user_id, person=person, curve=[]))
            return
        self._set_run(new)
        if not self.contacts or self._window_open():
            self._begin_airing(new, now)

    def _stop(self, now: datetime) -> None:
        """Handle the switch being turned off, or the window being confirmed closed."""
        run = self._run
        if not self.contacts:
            if run is not None and run.status in {Status.AIRING, Status.WAITING_FOR_CLOSE}:
                self._close(run, now, EndReason.CLOSED if run.reason is None else None)
            else:
                self._helper_open = False
                self._persist()
            return
        if run is None:
            return
        if run.status is Status.WAITING_FOR_OPEN:
            self._set_run(None)
        elif run.status is Status.AIRING:
            if self._window_open():
                self._set_run(None)
            else:
                self._close(run, now, EndReason.CLOSED)

    def _advance(self, now: datetime) -> None:
        """Apply every transition that is due, until the run is at rest."""
        for _ in range(MAX_STEPS):
            if self._run is None or not self._step(self._run, now):
                return

    def _step(self, run: Run, now: datetime) -> bool:
        """
        Apply one transition of the run if one is due.

        Returns:
            Whether the run changed and has to be looked at again.

        """
        match run.status:
            case Status.WAITING_FOR_OPEN:
                return self._step_waiting_for_open(run, now)
            case Status.AIRING:
                return self._step_airing(run, now)
            case Status.WAITING_FOR_CLOSE:
                return self._step_waiting_for_close(run, now)
            case Status.OBSERVING:
                return self._step_observing(run, now)
        return False

    def _step_waiting_for_open(self, run: Run, now: datetime) -> bool:
        if self._window_open():
            self._begin_airing(run, now)
            return True
        if now - run.requested_at >= WAIT_FOR_OPEN:
            self._set_run(None)
            self._alerts.not_opened(run)
            return True
        return False

    def _step_airing(self, run: Run, now: datetime) -> bool:
        if self._windows_closed():
            self._close(run, now, EndReason.CLOSED)
            return True
        started_at = run.started_at or now
        reading, outdoor = self._reading(), self._outdoor()
        limits = self._limits()
        assessment = assess(
            reading,
            limits,
            outdoor,
            start_ah=run.start_ah,
            return_moisture=self._learning.values.return_moisture,
            started_keys=run.exceeded_keys_at_start,
        )
        if assessment.unreadable and self._resumed_at is not None and now - self._resumed_at < RESUME_GRACE:
            return False
        reason = end_reason(
            elapsed_s=(now - started_at).total_seconds(),
            reading=reading,
            limits=limits,
            assessment=assessment,
            started_exceeded=run.exceeded_at_start,
            recommended_s=run.recommended_s,
            max_s=self.subentry.data[CONF_MAX_DURATION] * 60,
        )
        if reason is None:
            return False
        run.reason = reason.value
        run.notified_at = now
        if assessment.humidity_blocked_by_outdoor:
            run.hints.append(HINT_HUMIDITY_OUTDOOR)
        if assessment.temperature_blocked_by_outdoor:
            run.hints.append(HINT_TEMPERATURE_OUTDOOR)
        run.open_at_end = list(assessment.open_values)
        run.unreadable_at_end = list(assessment.unreadable)
        if reason is EndReason.COLD:
            self._guard.cooling_sent = True
            self._stored["guard"] = self._guard.to_dict()
        run.status = Status.WAITING_FOR_CLOSE
        self._persist()
        self._alerts.ended(run, reason, reading=reading, outdoor=outdoor, limits=limits)
        return True

    def _step_waiting_for_close(self, run: Run, now: datetime) -> bool:
        waited = now - (run.notified_at or now)
        if self.contacts:
            if self._windows_closed():
                self._close(run, now, None)
                return True
            if waited >= WAIT_FOR_CLOSE_CONTACT:
                self._set_run(None)
                return True
        elif waited >= WAIT_FOR_CLOSE_HELPER:
            self._set_run(None)
            return True
        elif not run.reminder_sent and waited >= self._max_open() and self._cold_outside():
            run.reminder_sent = True
            self._persist()
            self._alerts.reminder(round(self._max_open().total_seconds() / 60))
        return False

    def _step_observing(self, run: Run, now: datetime) -> bool:
        closed_at = run.closed_at or now
        if self.contacts and self._window_open():
            self._finish(now, interrupted=True)
            return True
        if run.over_limit_after_s is None and self._over_limit():
            run.over_limit_after_s = round((now - closed_at).total_seconds())
            self._persist()
        if now - closed_at >= timedelta(minutes=self.subentry.data[CONF_OBSERVATION]):
            self._finish(now, interrupted=False)
            return True
        return False

    def _over_limit(self) -> bool:
        humidity = self._reading().humidity
        return humidity is not None and humidity > self.subentry.data[CONF_HUMIDITY_MAX]

    def _begin_airing(self, run: Run, now: datetime) -> None:
        """Start ventilating once the window is open (specification 5.1)."""
        self._note_start(run, now)
        self._persist()

    def _note_start(self, run: Run, now: datetime) -> None:
        """Record the values and the surroundings an open window starts with."""
        reading, outdoor = self._reading(), self._outdoor()
        assessment = assess(
            reading,
            self._limits(),
            outdoor,
            start_ah=reading.absolute_humidity,
            return_moisture=self._learning.values.return_moisture,
        )
        run.exceeded_keys_at_start = list(assessment.exceeded)
        run.status = Status.AIRING
        run.started_at = now
        run.start_ah = reading.absolute_humidity
        run.values_start = snapshot(reading)
        run.exceeded_at_start = bool(assessment.exceeded)
        run.recommended_s = self._recommended_minutes(reading, outdoor) * 60
        run.environment = self._environment(now, outdoor)

    def _close(self, run: Run, now: datetime, reason: EndReason | None) -> None:
        """Note that the window is closed: the observation starts."""
        if reason is not None:
            run.reason = reason.value
        self._note_closed(run, now)
        self._helper_open = False
        self._persist()

    def _note_closed(self, run: Run, now: datetime) -> None:
        run.closed_at = now
        run.values_end = snapshot(self._reading())
        run.heating_end = self._heating()
        run.status = Status.OBSERVING

    def _follow_opening(self, now: datetime) -> None:
        """Follow a window that is opened without a run; the start buffer needs it even when nothing is recorded (8.1)."""
        if not self.contacts:
            self._openings.drop()
            return
        self._openings.update(
            now,
            window_open=self._window_open(),
            window_closed=self._windows_closed(),
            idle=self._run is None,
            minimum=self._min_opening(),
            observation=timedelta(minutes=self.subentry.data[CONF_OBSERVATION]),
            values=snapshot(self._reading()),
            over_limit=self._over_limit(),
        )

    def _min_opening(self) -> timedelta:
        return timedelta(minutes=house_settings(self.config_entry).get(CONF_MIN_OPENING, DEFAULT_MIN_OPENING))

    def _start_buffer(self) -> timedelta:
        return timedelta(seconds=house_settings(self.config_entry).get(CONF_START_BUFFER, DEFAULT_START_BUFFER))

    def _begin_opening(self, now: datetime) -> Run:
        opening = Run(status=Status.WAITING_FOR_OPEN, requested_at=now, mode=MODE_CONTACT)
        self._note_start(opening, now)
        return opening

    def _finish_opening(self, opening: Run, now: datetime, interrupted: bool) -> None:
        """Log an opening apart from the runs; it counts in none of their figures."""
        if not house_settings(self.config_entry).get(CONF_RECORD_OPENINGS, DEFAULT_RECORD_OPENINGS):
            return
        opened_for = (opening.closed_at or now) - (opening.started_at or now)
        entry = self._entry(
            opening,
            now,
            interrupted=interrupted,
            kind=KIND_SHORT if opened_for < self._min_opening() else KIND_OBSERVED,
        )
        self._stored["openings"].append(entry)
        trim_openings(self._stored["openings"])
        self._learning.learn(entry)
        self._state.save()
        if self._write_copy():
            self.config_entry.async_create_task(
                self.hass, async_append_copy(self.hass, entry), f"{DOMAIN} protocol copy"
            )

    def _write_copy(self) -> bool:
        return house_settings(self.config_entry).get(CONF_PROTOCOL_COPY, DEFAULT_PROTOCOL_COPY)

    def _entry(self, run: Run, now: datetime, *, interrupted: bool, kind: str) -> dict[str, Any]:
        return build_entry(
            run,
            room=self.subentry.title,
            room_id=self.subentry.subentry_id,
            volume=float(self.subentry.data.get(CONF_VOLUME) or 0),
            limits=self._limits(),
            values_after=snapshot(self._reading()),
            finished_at=now,
            interrupted=interrupted,
            kind=kind,
        )

    def _finish(self, now: datetime, *, interrupted: bool) -> None:
        """End the observation: store the protocol entry and return to rest."""
        run = self._run
        if run is None:
            return
        entry = self._entry(run, now, interrupted=interrupted, kind=KIND_STARTED)
        protocol = self._stored["protocol"]
        protocol.append(entry)
        trim_protocol(protocol)
        self._learning.learn(entry)
        if (heat := entry["ergebnis"].get("waerme_kwh")) is not None:
            self._stored["heat_total_kwh"] = round(self._stored["heat_total_kwh"] + heat, 4)
        self._set_run(None)
        self.config_entry.async_create_task(
            self.hass, async_publish(self.hass, entry, write_copy=self._write_copy()), f"{DOMAIN} protocol"
        )

    def _learn_from_openings(self) -> bool | None:
        """
        Tell whether openings without a start take part in the learned values the room uses.

        Returns:
            The setting of the room, or None without contacts, where openings cannot be detected.

        """
        return self._stored.get("learn_from_openings", DEFAULT_LEARN_FROM_OPENINGS) if self.contacts else None

    def _applied(self) -> LearnedValues:
        values = self._learning.values
        return values.with_openings() if self._learn_from_openings() else values

    def _recommended_minutes(self, reading: Reading, outdoor: Outdoor) -> int:
        """
        Return the recommended duration in whole minutes: from the learned values once there are enough, else the rule of thumb.

        Returns:
            Minutes, at least 1 and at most the room's maximum duration.

        """
        max_minutes = self.subentry.data[CONF_MAX_DURATION]
        if reading.temperature is not None:
            humidity_start: float | None = None
            target: float | None = None
            start_ah = reading.absolute_humidity
            if start_ah is not None and reading.humidity is not None:
                limit_ah = absolute_humidity(reading.temperature, self._limits().humidity_max)
                if start_ah > limit_ah:
                    humidity_start = start_ah
                    _, target = humidity_target(
                        limit_ah=limit_ah,
                        start_ah=start_ah,
                        return_moisture=self._learning.values.return_moisture,
                        outdoor_ah=outdoor.absolute_humidity,
                    )
            learned = recommended_duration_s(
                self._applied(),
                room_temperature=reading.temperature,
                outdoor_temperature=outdoor.temperature,
                max_duration_s=max_minutes * 60,
                humidity_start=humidity_start,
                humidity_target=target,
                humidity_outdoor=outdoor.absolute_humidity,
            )
            if learned is not None:
                return max(round(learned / 60), 1)
        return recommended_minutes(outdoor_temperature=outdoor.temperature, max_minutes=max_minutes)

    def _compute(self) -> RoomData:
        """
        Add the protocol figures to the state of the run.

        Returns:
            The current state of the room.

        """
        protocol = self._stored["protocol"]
        last = protocol[-1] if protocol else None
        observed = [entry for entry in self.openings if entry.get("art") == KIND_OBSERVED]
        learned, applied = self._learning.values, self._applied()
        reading, outdoor = self._reading(), self._outdoor()
        rate = (
            None
            if reading.temperature is None or outdoor.temperature is None
            else expected_rate(applied, room_temperature=reading.temperature, outdoor_temperature=outdoor.temperature)
        )
        return replace(
            self._compute_run(),
            run_count=len(protocol),
            last_run=None if last is None else summary(last),
            heat_last_kwh=None if last is None else last.get("ergebnis", {}).get("waerme_kwh"),
            heat_total_kwh=self._stored["heat_total_kwh"],
            exchange_k=applied.exchange,
            exchange_rate=None if rate is None else round(rate, 2),
            exchange_count=applied.exchange_count,
            return_moisture=learned.return_moisture,
            return_moisture_count=learned.return_moisture_count,
            opening_count=len(observed),
            short_opening_count=len(self.openings) - len(observed),
            last_opening=summary(observed[-1]) if observed else None,
            learn_from_openings=self._learn_from_openings(),
            exchange_started=(learned.exchange, learned.exchange_count),
            exchange_all=(learned.exchange_all, learned.exchange_all_count),
        )

    def _compute_run(self) -> RoomData:
        """
        Combine the run, the contacts and the outdoor temperature into what the entities show.

        Returns:
            The current state of the room.

        """
        run = self._run
        recommended = self._recommended_minutes(self._reading(), self._outdoor())
        window_open = None if self._contacts_unknown() else self._window_open()
        if run is None:
            return RoomData(Status.IDLE, self._helper_open and not self.contacts, window_open, recommended)

        ventilating = run.status in {Status.WAITING_FOR_OPEN, Status.AIRING} if self.contacts else self._helper_open
        ends_at: datetime | None = None
        remaining: timedelta | None = None
        open_values = tuple(run.open_at_end)
        if run.status is Status.AIRING and run.started_at is not None:
            now = dt_util.utcnow()
            end = run.started_at + timedelta(seconds=run.recommended_s)
            if now < end:
                ends_at, remaining = end, end - now
            open_values = assess(
                self._reading(),
                self._limits(),
                self._outdoor(),
                start_ah=run.start_ah,
                return_moisture=self._learning.values.return_moisture,
                started_keys=run.exceeded_keys_at_start,
            ).open_values
        return RoomData(
            run.status,
            ventilating,
            window_open,
            recommended,
            ends_at,
            remaining,
            open_values,
            fresh_air=run.status is Status.AIRING and not run.exceeded_at_start,
            reason=run.reason,
            hints=tuple(run.hints),
        )

    def _max_open(self) -> timedelta:
        return timedelta(minutes=self.subentry.data[CONF_MAX_OPEN_DURATION])

    def _cold_outside(self) -> bool:
        """
        Tell whether an open window costs heat: outside is colder than the heating limit, or not known to be warmer.

        Returns:
            True when an alarm about a window left open makes sense.

        """
        limit = house_settings(self.config_entry).get(CONF_HEATING_LIMIT, DEFAULT_HEATING_LIMIT)
        outdoor = self._outdoor().temperature
        return outdoor is None or outdoor < limit

    def _open_names(self) -> list[str]:
        return [
            state.name
            for entity_id in self.contacts
            if (state := self.hass.states.get(entity_id)) is not None and state.state == STATE_ON
        ]

    def _zone_people(self) -> int | None:
        zone_id = house_settings(self.config_entry).get(CONF_ZONE)
        state = self.hass.states.get(zone_id) if zone_id else None
        try:
            return None if state is None else int(state.state)
        except ValueError:
            return None

    def _watch(self, now: datetime) -> None:
        """Alarm about windows that are open too long, cool the room down or are left when everyone is away (8)."""
        count = self._zone_people()
        previous = self._zone_count
        if count is not None:
            self._zone_count = count
        if previous and count == 0 and self._window_open():
            self._alerts.nobody_home(self._open_names())
            run = self._run
            if self.contacts and run is not None and run.status in {Status.AIRING, Status.WAITING_FOR_CLOSE}:
                self._set_run(None)

        run = self._run
        if not self.contacts:
            return
        before = self._guard.to_dict()
        if run is not None and run.status in {Status.WAITING_FOR_OPEN, Status.AIRING}:
            self._guard.opened_at = None
            self._guard.too_long_sent = False
            if (after := self._guard.to_dict()) != before:
                self._stored["guard"] = after
                self._state.save()
            return
        if self._contacts_unknown():
            return
        data = self.subentry.data
        reading = self._reading()
        alarms = guard_alarms(
            self._guard,
            now=now,
            window_open=self._window_open(),
            temperature=reading.temperature,
            alarm_min_temperature=data[CONF_ALARM_MIN_TEMPERATURE],
            max_open=self._max_open(),
            outdoor_temperature=self._outdoor().temperature,
            heating_limit=house_settings(self.config_entry).get(CONF_HEATING_LIMIT, DEFAULT_HEATING_LIMIT),
        )
        if (after := self._guard.to_dict()) != before:
            self._stored["guard"] = after
            self._state.save()
        for kind in alarms:
            self._alerts.guard(
                kind,
                minutes=round(self._max_open().total_seconds() / 60),
                windows=self._open_names(),
                temperature=reading.temperature,
                limit=data[CONF_ALARM_MIN_TEMPERATURE],
            )

    def _window_open(self) -> bool:
        if not self.contacts:
            return self._helper_open
        return any(
            (state := self.hass.states.get(entity_id)) is not None and state.state == STATE_ON
            for entity_id in self.contacts
        )

    def _contacts_unknown(self) -> bool:
        """
        Tell whether no contact reports open and at least one has no usable state.

        Returns:
            True when the window state of a room with contacts cannot be told.

        """
        if not self.contacts or self._window_open():
            return False
        return any(
            (state := self.hass.states.get(entity_id)) is None or state.state not in {STATE_ON, STATE_OFF}
            for entity_id in self.contacts
        )

    def _windows_closed(self) -> bool:
        """
        Tell whether every contact reports closed; a contact without a state yet or unavailable is not known closed.

        Returns:
            True only for a room with contacts that all report off.

        """
        return bool(self.contacts) and all(
            (state := self.hass.states.get(entity_id)) is not None and state.state == STATE_OFF
            for entity_id in self.contacts
        )

    def _limits(self) -> Limits:
        data = self.subentry.data
        return Limits(
            temperature_min=data[CONF_TEMPERATURE_MIN],
            temperature_max=data[CONF_TEMPERATURE_MAX],
            humidity_max=data[CONF_HUMIDITY_MAX],
            voc_max=data[CONF_VOC_MAX],
            pm25_max=data[CONF_PM25_MAX],
            pm10_max=data[CONF_PM10_MAX],
            co2_max=data[CONF_CO2_MAX],
        )

    def _reading(self) -> Reading:
        data = self.subentry.data
        return Reading(
            temperature=self._temperature(data.get(CONF_TEMPERATURE)),
            humidity=self._number(data.get(CONF_HUMIDITY)),
            voc=self._number(data.get(CONF_VOC)),
            pm25=self._number(data.get(CONF_PM25)),
            pm10=self._number(data.get(CONF_PM10)),
            co2=self._number(data.get(CONF_CO2)),
        )

    def _outdoor(self) -> Outdoor:
        """
        Read the outdoor values; absolute humidity is computed from the relative one when only that is configured.

        Returns:
            The known outdoor values.

        """
        settings = house_settings(self.config_entry)
        temperature = self._temperature(settings.get(CONF_OUTDOOR_TEMPERATURE))
        humidity = self._number(settings.get(CONF_OUTDOOR_ABSOLUTE_HUMIDITY))
        if humidity is None and temperature is not None:
            relative = self._number(settings.get(CONF_OUTDOOR_RELATIVE_HUMIDITY))
            if relative is not None:
                humidity = absolute_humidity(temperature, relative)
        return Outdoor(temperature, humidity)

    def _number(self, entity_id: str | None) -> float | None:
        """
        Read a numeric state; a missing, unavailable or non-numeric sensor is simply unknown.

        Returns:
            The value, or None.

        """
        if not entity_id or (state := self.hass.states.get(entity_id)) is None:
            return None
        try:
            value = float(state.state)
        except ValueError:
            return None
        return value if math.isfinite(value) else None

    def _temperature(self, entity_id: str | None) -> float | None:
        """
        Read a temperature sensor in °C, converting from the unit it reports.

        Returns:
            The temperature in °C, or None.

        """
        value = self._number(entity_id)
        if value is None or entity_id is None:
            return None
        state = self.hass.states.get(entity_id)
        unit = UnitOfTemperature.CELSIUS if state is None else state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
        if unit is None:
            return value
        try:
            return TemperatureConverter.convert(value, unit, UnitOfTemperature.CELSIUS)
        except HomeAssistantError:
            return None

    def _heating(self) -> dict[str, Any]:
        thermostat = self.subentry.data.get(CONF_THERMOSTAT)
        state = self.hass.states.get(thermostat) if thermostat else None
        if state is None:
            return {}
        return {
            "soll": state.attributes.get("temperature"),
            "aktion": state.attributes.get("hvac_action"),  # codespell:ignore aktion
        }

    def _environment(self, now: datetime, outdoor: Outdoor) -> dict[str, Any]:
        """
        Collect the surroundings of a run for the protocol (specification 9.1).

        Returns:
            The values by their protocol keys; unknown ones are None.

        """
        local = dt_util.as_local(now)
        environment: dict[str, Any] = {
            "t_aussen": outdoor.temperature,
            "ah_aussen": None if outdoor.absolute_humidity is None else round(outdoor.absolute_humidity, 2),
            "fenster_offen_raum": self._window_open(),
            "monat": local.month,
            "stunde": local.hour,
        }
        weather_id = house_settings(self.config_entry).get(CONF_WEATHER)
        weather = self.hass.states.get(weather_id) if weather_id else None
        environment["wetter"] = None if weather is None else weather.state
        for key, attribute in ENVIRONMENT_WEATHER_ATTRIBUTES.items():
            environment[key] = None if weather is None else weather.attributes.get(attribute)
        heating = self._heating()
        environment["heizung_soll"] = heating.get("soll")
        environment["heizung_aktion"] = heating.get("aktion")  # codespell:ignore aktion
        thermostat = self.subentry.data.get(CONF_THERMOSTAT)
        thermostat_state = self.hass.states.get(thermostat) if thermostat else None
        environment["heizung_modus"] = None if thermostat_state is None else thermostat_state.state
        environment["andere_fenster_offen"], environment["andere_fenster_offen_etage"] = self._other_windows()
        return environment

    def _other_windows(self) -> tuple[int, int]:
        """
        Count the open windows of the other rooms, and of those on the same floor.

        Returns:
            The count of all other rooms and the count on the same floor.

        """
        rooms = getattr(self.config_entry, "runtime_data", None)
        if rooms is None:
            return 0, 0
        areas = ar.async_get(self.hass)
        own_area = areas.async_get_area(self.subentry.data.get(CONF_AREA, ""))
        own_floor = own_area.floor_id if own_area else None
        total = on_floor = 0
        for room_id, other in rooms.rooms.items():
            if room_id == self.subentry.subentry_id or other.data is None or not other.data.window_open:
                continue
            total += 1
            area = areas.async_get_area(other.subentry.data.get(CONF_AREA, ""))
            if own_floor is not None and area is not None and area.floor_id == own_floor:
                on_floor += 1
        return total, on_floor
