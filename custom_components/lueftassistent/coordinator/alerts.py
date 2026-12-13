"""Send the notifications of one room: the countdown, the end of a run and the window alarms (specification 7 and 8)."""

import asyncio
from datetime import datetime
from typing import TYPE_CHECKING

from custom_components.lueftassistent.const import CONF_COUNTDOWN_NOTIFICATION, CONF_VOLUME, CONF_ZONE, DOMAIN, Status
from custom_components.lueftassistent.coordinator import messages
from custom_components.lueftassistent.data import house_settings
from custom_components.lueftassistent.utils.airing import EndReason, Limits, Outdoor, Reading
from custom_components.lueftassistent.utils.physics import air_changes, heat_loss_kwh

if TYPE_CHECKING:
    from collections.abc import Coroutine

    from custom_components.lueftassistent.coordinator.notifier import Notifier
    from custom_components.lueftassistent.coordinator.room import RoomCoordinator, RoomData
    from custom_components.lueftassistent.coordinator.run import Run

FRESH_START_S = 45


class RoomAlerts:
    """Turn what happens in a room into notifications for the right phones."""

    def __init__(self, coordinator: RoomCoordinator, notifier: Notifier) -> None:
        """Create the alerts of one room."""
        self._coordinator = coordinator
        self._notifier = notifier
        self._countdown: tuple[object, ...] | None = None
        self._countdown_user: str | None = None
        self._shown: tuple[Run, RoomData] | None = None
        self._lock = asyncio.Lock()

    def _run_in_background(self, coroutine: Coroutine[object, object, None]) -> None:
        coordinator = self._coordinator
        coordinator.config_entry.async_create_task(
            coordinator.hass, self._in_order(coroutine), f"{DOMAIN} notification"
        )

    async def _in_order(self, coroutine: Coroutine[object, object, None]) -> None:
        async with self._lock:
            await coroutine

    @property
    def _room(self) -> str:
        return self._coordinator.subentry.title

    @property
    def _has_contacts(self) -> bool:
        return bool(self._coordinator.contacts)

    def sync_countdown(self, run: Run | None, data: RoomData, now: datetime) -> None:
        """Show the countdown while the room is ventilated, update it when it changes, and remove it afterwards."""
        shown = (
            run is not None
            and run.status is Status.AIRING
            and run.started_at is not None
            and self._coordinator.subentry.data.get(CONF_COUNTDOWN_NOTIFICATION, True)
        )
        if shown and run is not None and run.started_at is not None:
            elapsed = int((now - run.started_at).total_seconds() // 60) if data.ends_at is not None else None
            key = (data.ends_at, data.open_values, data.fresh_air, elapsed)
            self._shown = (run, data)
            if key != self._countdown:
                first = (
                    self._countdown is None
                    and run.started_at is not None
                    and ((now - run.started_at).total_seconds() < FRESH_START_S)
                )
                self._countdown, self._countdown_user = key, run.user_id
                self._run_in_background(self._send_countdown(run, data, now, first=first))
        elif self._countdown is not None:
            user_id, self._countdown, self._shown = self._countdown_user, None, None
            self._run_in_background(self._clear_countdown(user_id))

    def countdown_cleared(self, now: datetime) -> None:
        """Send the countdown again at once when it was swiped away while the room is still being ventilated."""
        if self._countdown is not None and self._shown is not None:
            run, data = self._shown
            self._run_in_background(self._send_countdown(run, data, now, first=False))

    async def _send_countdown(self, run: Run, data: RoomData, now: datetime, *, first: bool) -> None:
        texts = await self._notifier.async_texts()
        title, message, payload = messages.countdown(
            texts,
            room=self._room,
            room_id=self._coordinator.subentry.subentry_id,
            run=run,
            ends_at=data.ends_at,
            open_values=data.open_values,
            fresh_air=data.fresh_air,
            now=now,
            first=first,
        )
        await self._notifier.async_send(self._notifier.person(run.user_id), title, message, payload)

    async def _clear_countdown(self, user_id: str | None) -> None:
        await self._notifier.async_clear(
            self._notifier.person(user_id), messages.tag(self._coordinator.subentry.subentry_id, messages.LIVE_SUFFIX)
        )

    def not_opened(self, run: Run) -> None:
        """Tell that no window was opened after the start."""
        self._run_in_background(self._send_not_opened(run.user_id))

    async def _send_not_opened(self, user_id: str | None) -> None:
        texts = await self._notifier.async_texts()
        title, message, payload = messages.not_opened(
            texts, room=self._room, room_id=self._coordinator.subentry.subentry_id
        )
        await self._notifier.async_send(self._notifier.person(user_id), title, message, payload)

    def ended(self, run: Run, reason: EndReason, *, reading: Reading, outdoor: Outdoor, limits: Limits) -> None:
        """Tell that the window can be closed."""
        self._run_in_background(self._send_ended(run, reason, reading, outdoor, limits))

    async def _send_ended(
        self, run: Run, reason: EndReason, reading: Reading, outdoor: Outdoor, limits: Limits
    ) -> None:
        coordinator = self._coordinator
        texts = await self._notifier.async_texts()
        title, message, payload = messages.ending(
            texts,
            room=self._room,
            room_id=coordinator.subentry.subentry_id,
            run=run,
            reason=reason,
            reading=reading,
            temperature_min=limits.temperature_min,
            outdoor_temperature=outdoor.temperature,
            heat_kwh=self._heat_kwh(run, reading, outdoor),
            has_contacts=self._has_contacts,
        )
        await self._notifier.async_send(self._notifier.person(run.user_id), title, message, payload)

    def _heat_kwh(self, run: Run, reading: Reading, outdoor: Outdoor) -> float | None:
        start = run.values_start
        volume = float(self._coordinator.subentry.data.get(CONF_VOLUME) or 0)
        ah_now = reading.absolute_humidity
        if not (volume > 0 and "ah" in start and "t" in start and ah_now is not None) or reading.temperature is None:
            return None
        if outdoor.absolute_humidity is None or outdoor.temperature is None:
            return None
        changes = air_changes(start["ah"], ah_now, outdoor.absolute_humidity)
        if changes is None:
            return None
        return heat_loss_kwh(volume, changes, (start["t"] + reading.temperature) / 2, outdoor.temperature)

    def reminder(self, minutes: int) -> None:
        """Ask everyone to confirm a closed window in a room without contacts."""
        self._run_in_background(self._send_alarm("reminder", minutes=minutes))

    def guard(self, kind: str, *, minutes: int, windows: list[str], temperature: float | None, limit: float) -> None:
        """Alarm everyone about an open window."""
        self._run_in_background(
            self._send_alarm(kind, minutes=minutes, windows=windows, temperature=temperature, limit=limit)
        )

    async def _send_alarm(
        self,
        kind: str,
        *,
        minutes: int = 0,
        windows: list[str] | None = None,
        temperature: float | None = None,
        limit: float = 0.0,
    ) -> None:
        texts = await self._notifier.async_texts()
        title, message, payload = messages.alarm(
            texts,
            room=self._room,
            room_id=self._coordinator.subentry.subentry_id,
            kind=kind,
            has_contacts=self._has_contacts,
            minutes=texts.minutes(minutes),
            windows=", ".join(windows) if windows else texts.get("window_unconfirmed"),
            temperature="" if temperature is None else texts.number(temperature),
            limit=texts.number(limit),
        )
        await self._notifier.async_send(self._notifier.everyone(), title, message, payload)

    def nobody_home(self, windows: list[str]) -> None:
        """Alarm everyone that a window is open although all have left the zone."""
        self._run_in_background(self._send_nobody_home(windows))

    async def _send_nobody_home(self, windows: list[str]) -> None:
        coordinator = self._coordinator
        texts = await self._notifier.async_texts()
        zone_id = house_settings(coordinator.config_entry).get(CONF_ZONE)
        zone = coordinator.hass.states.get(zone_id) if zone_id else None
        title, message, payload = messages.alarm(
            texts,
            room=self._room,
            room_id=coordinator.subentry.subentry_id,
            kind="nobody",
            has_contacts=self._has_contacts,
            windows=", ".join(windows) or texts.get("window_unconfirmed"),
            zone=zone.name if zone else texts.get("zone_fallback"),
        )
        await self._notifier.async_send(self._notifier.everyone(), title, message, payload)
