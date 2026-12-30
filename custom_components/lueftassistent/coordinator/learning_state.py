"""The learned values of one room, kept in the room's stored state (specification 10)."""

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

from custom_components.lueftassistent.utils.learning import (
    DEFAULT_MAX_OPENING_S,
    LEARNING_RULES,
    LearnedValues,
    initial_values,
    relearn,
    update,
)
from homeassistant.util import dt as dt_util


class RoomLearning:
    """
    Read, update, reset and recompute the two numbers a room has learned.

    The values live under "learned" in the room's stored state. A room that has none yet, such as one with a protocol
    from before the learning model, is computed from its protocol once. A reset keeps the values with zero counts and
    notes when it happened, so a later recomputation only looks at what was protocolled afterwards.

    The values are stamped with the version of the rules that produced them. When the rules change, in either direction,
    the values are recomputed from the protocol on the next start, so the protocol itself is never touched.

    The air exchange is kept twice, from started runs alone and together with the openings nobody started a run for.
    """

    def __init__(self, stored: dict[str, Any], room_type: str, max_opening_s: float = DEFAULT_MAX_OPENING_S) -> None:
        """
        Take over the room's stored state.

        Args:
            stored: The room's mutable state; its "protocol" and "openings" are the source for a recomputation.
            room_type: The room type whose return-moisture start value applies until r has been learned.
            max_opening_s: The longest opening without a start that may teach, in seconds.

        """
        self._stored = stored
        self.room_type = room_type
        self.max_opening_s = max_opening_s
        learned = stored.get("learned")
        if not isinstance(learned, dict) or learned.get("rules") != LEARNING_RULES:
            self.relearn()

    @property
    def reset_at(self) -> datetime | None:
        """When the learned values were last reset, or None if they never were."""
        return _parse(self._stored["learned"].get("reset_at"))

    @property
    def values(self) -> LearnedValues:
        """The learned values; r follows the room type's start value while nothing has been learned for it."""
        stored = self._stored["learned"]
        start = initial_values(self.room_type)
        count = int(stored.get("return_moisture_count", 0))
        learned_r = _float(stored.get("return_moisture"))
        return LearnedValues(
            exchange=_float(stored.get("exchange")),
            exchange_count=int(stored.get("exchange_count", 0)),
            return_moisture=learned_r if count and learned_r is not None else start.return_moisture,
            return_moisture_count=count,
            exchange_all=_float(stored.get("exchange_all")),
            exchange_all_count=int(stored.get("exchange_all_count", 0)),
        )

    def learn(self, entry: Mapping[str, Any]) -> None:
        """Take one more protocol entry into the learned values."""
        self._store(update(self.values, entry, max_opening_s=self.max_opening_s))

    def reset(self, now: datetime | None = None) -> None:
        """Forget what was learned: counts go to zero, r returns to the room type's start value, k to unknown."""
        self._store(initial_values(self.room_type), reset_at=now or dt_util.utcnow())

    def relearn(self) -> None:
        """
        Recompute the learned values from the stored protocol, counting only entries written after the last reset.

        The protocol keeps at most 1000 runs and 500 openings per room, so older ones no longer take part.
        """
        reset_at = self.reset_at if isinstance(self._stored.get("learned"), dict) else None
        entries = [
            entry
            for entry in (*self._stored.get("protocol", []), *self._stored.get("openings", []))
            if reset_at is None or (_finished(entry) or datetime.min.replace(tzinfo=UTC)) > reset_at
        ]
        self._store(relearn(entries, self.room_type, max_opening_s=self.max_opening_s), reset_at=reset_at)

    def _store(self, values: LearnedValues, *, reset_at: datetime | None = None) -> None:
        previous = self._stored.get("learned")
        if reset_at is None and isinstance(previous, dict):
            kept = previous.get("reset_at")
        else:
            kept = None if reset_at is None else reset_at.isoformat()
        self._stored["learned"] = {
            "exchange": values.exchange,
            "exchange_count": values.exchange_count,
            "exchange_all": values.exchange_all,
            "exchange_all_count": values.exchange_all_count,
            "return_moisture": values.return_moisture,
            "return_moisture_count": values.return_moisture_count,
            "reset_at": kept,
            "rules": LEARNING_RULES,
        }


def _float(value: Any) -> float | None:
    return None if isinstance(value, bool) or not isinstance(value, int | float) else float(value)


def _parse(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    parsed = dt_util.parse_datetime(value)
    return None if parsed is None else dt_util.as_utc(parsed)


def _finished(entry: Mapping[str, Any]) -> datetime | None:
    """Return when the entry was written: the window closed (or the run started) plus the observation."""
    closed = _parse(entry.get("ende")) or _parse(entry.get("start"))  # codespell:ignore ende
    if closed is None:
        return None
    observed = entry.get("nachbeobachtung_s")
    return closed + timedelta(seconds=observed) if isinstance(observed, int | float) else closed
