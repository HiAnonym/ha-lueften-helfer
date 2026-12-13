"""The window guard: when an open window needs an alarm while no ventilation run is going (specification 8)."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from homeassistant.util import dt as dt_util

TOO_LONG = "too_long"
COOLING = "cooling"
COOLING_REARM_MARGIN = 0.5


@dataclass(slots=True)
class GuardState:
    """What the guard remembers about the current opening of a room's windows."""

    opened_at: datetime | None = None
    too_long_sent: bool = False
    cooling_sent: bool = False

    def to_dict(self) -> dict[str, Any]:
        """
        Return the state as JSON-compatible data.

        Returns:
            The stored form.

        """
        return {
            "opened_at": None if self.opened_at is None else self.opened_at.isoformat(),
            "too_long_sent": self.too_long_sent,
            "cooling_sent": self.cooling_sent,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> GuardState:
        """
        Read a stored state; anything unreadable is a fresh state.

        Returns:
            The state.

        """
        opened_at = dt_util.parse_datetime(data["opened_at"]) if isinstance(data.get("opened_at"), str) else None
        return cls(opened_at, bool(data.get("too_long_sent")), bool(data.get("cooling_sent")))


def guard_alarms(
    state: GuardState,
    *,
    now: datetime,
    window_open: bool,
    temperature: float | None,
    alarm_min_temperature: float,
    max_open: timedelta,
    outdoor_temperature: float | None,
    heating_limit: float,
) -> list[str]:
    """
    Update the guard for one moment and return the alarms that are due.

    A room that has windows is alarmed once per opening when it stays open longer than allowed while it is colder
    than the heating limit outside (or not known to be warmer), and once when it cools below the alarm temperature;
    the cooling alarm comes back only after the room was warm enough again in between.

    Returns:
        The due alarms, ``too_long`` and ``cooling``.

    """
    if not window_open:
        state.opened_at = None
        state.too_long_sent = False
        state.cooling_sent = False
        return []
    if state.opened_at is None:
        state.opened_at = now
    alarms: list[str] = []
    cold_outside = outdoor_temperature is None or outdoor_temperature < heating_limit
    if not state.too_long_sent and cold_outside and now - state.opened_at >= max_open:
        state.too_long_sent = True
        alarms.append(TOO_LONG)
    if temperature is not None:
        if temperature < alarm_min_temperature and not state.cooling_sent:
            state.cooling_sent = True
            alarms.append(COOLING)
        elif temperature >= alarm_min_temperature + COOLING_REARM_MARGIN:
            state.cooling_sent = False
    return alarms
