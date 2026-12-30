"""One ventilation run as plain data, so it can be stored and resumed (specification 5)."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from custom_components.lueftassistent.const import Status
from homeassistant.util import dt as dt_util

type Snapshot = dict[str, float]

MODE_CONTACT = "kontakt"
MODE_HELPER = "helfer"

HINT_HUMIDITY_OUTDOOR = "humidity_outdoor"
HINT_TEMPERATURE_OUTDOOR = "temperature_outdoor"


def _time(value: datetime | None) -> str | None:
    return None if value is None else value.isoformat()


def _parse(value: str | None) -> datetime | None:
    return None if value is None else dt_util.parse_datetime(value)


@dataclass(slots=True)
class Run:
    """A ventilation run from the switch being turned on until the observation ends."""

    status: Status
    requested_at: datetime
    mode: str
    user_id: str | None = None
    person: str | None = None
    continued: bool = False
    started_at: datetime | None = None
    recommended_s: int = 0
    exceeded_at_start: bool = False
    start_ah: float | None = None
    values_start: Snapshot = field(default_factory=dict)
    environment: dict[str, Any] = field(default_factory=dict)
    reason: str | None = None
    hints: list[str] = field(default_factory=list)
    open_at_end: list[str] = field(default_factory=list)
    notified_at: datetime | None = None
    closed_at: datetime | None = None
    values_end: Snapshot = field(default_factory=dict)
    heating_end: dict[str, Any] = field(default_factory=dict)
    over_limit_after_s: int | None = None
    exceeded_keys_at_start: list[str] = field(default_factory=list)
    unreadable_at_end: list[str] = field(default_factory=list)
    reminder_sent: bool = False
    curve: list[list[float | None]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """
        Return the run as JSON-compatible data.

        Returns:
            The stored form.

        """
        return {
            "status": self.status.value,
            "requested_at": _time(self.requested_at),
            "mode": self.mode,
            "user_id": self.user_id,
            "person": self.person,
            "continued": self.continued,
            "started_at": _time(self.started_at),
            "recommended_s": self.recommended_s,
            "exceeded_at_start": self.exceeded_at_start,
            "start_ah": self.start_ah,
            "values_start": self.values_start,
            "environment": self.environment,
            "reason": self.reason,
            "hints": self.hints,
            "open_at_end": self.open_at_end,
            "notified_at": _time(self.notified_at),
            "closed_at": _time(self.closed_at),
            "values_end": self.values_end,
            "heating_end": self.heating_end,
            "over_limit_after_s": self.over_limit_after_s,
            "exceeded_keys_at_start": self.exceeded_keys_at_start,
            "unreadable_at_end": self.unreadable_at_end,
            "reminder_sent": self.reminder_sent,
            "curve": self.curve,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Run | None:
        """
        Read a stored run.

        Returns:
            The run, or None when the stored data cannot be read.

        """
        try:
            requested_at = _parse(data["requested_at"])
            if requested_at is None:
                return None
            return cls(
                status=Status(data["status"]),
                requested_at=requested_at,
                mode=data["mode"],
                user_id=data.get("user_id"),
                person=data.get("person"),
                continued=bool(data.get("continued", False)),
                started_at=_parse(data.get("started_at")),
                recommended_s=int(data.get("recommended_s", 0)),
                exceeded_at_start=bool(data.get("exceeded_at_start", False)),
                start_ah=data.get("start_ah"),
                values_start=dict(data.get("values_start", {})),
                environment=dict(data.get("environment", {})),
                reason=data.get("reason"),
                hints=list(data.get("hints", [])),
                open_at_end=list(data.get("open_at_end", [])),
                notified_at=_parse(data.get("notified_at")),
                closed_at=_parse(data.get("closed_at")),
                values_end=dict(data.get("values_end", {})),
                heating_end=dict(data.get("heating_end", {})),
                over_limit_after_s=data.get("over_limit_after_s"),
                exceeded_keys_at_start=list(data.get("exceeded_keys_at_start", [])),
                unreadable_at_end=list(data.get("unreadable_at_end", [])),
                reminder_sent=bool(data.get("reminder_sent", False)),
                curve=[list(point) for point in data.get("curve", [])],
            )
        except KeyError, ValueError, TypeError:
            return None
