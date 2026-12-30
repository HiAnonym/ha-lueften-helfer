"""What a room learns from its protocol: air exchange k and return moisture r (specification 10)."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
import math
from typing import Any

from .physics import MAX_RETURN_MOISTURE
from .protocol_format import KIND_OBSERVED, is_opening
from .room_types import return_moisture_start

type Entry = Mapping[str, Any]

LEARNING_RULES = 3
MIN_RATE_PER_H = 0.5
MAX_RATE_PER_H = 60.0
MAX_LEARNED_RATE_PER_H = 25.0
MIN_LEARNED_DURATION_S = 3 * 60
MIN_HUMIDITY_DROP = 0.5
MIN_TEMPERATURE_DIFFERENCE = 2.0
MIN_OBSERVATION_S = 20 * 60
HELPER_WEIGHT = 0.5
OPENING_WEIGHT = 0.5
MIN_WEIGHT_SHARE = 0.2
START_RETURN_MOISTURE_ENTRIES = 2
MIN_ENTRIES_FOR_DURATION = 3
MIN_DURATION_S = 60.0
DEFAULT_MAX_OPENING_S = 30.0 * 60


@dataclass(frozen=True, slots=True)
class LearnedValues:
    """
    The two numbers a room has learned, the air exchange in two versions that are always computed side by side.

    Attributes:
        exchange: Air exchange k in 1/h per √K from started runs, or None before the first valid entry.
        exchange_count: Number of valid entries that went into k.
        return_moisture: Share r of the removed moisture that comes back, 0 to 0.8.
        return_moisture_count: Number of valid entries that went into r, not counting the start value.
        exchange_all: The same k from started runs and openings without a start.
        exchange_all_count: Number of valid entries that went into it.

    """

    exchange: float | None
    exchange_count: int
    return_moisture: float
    return_moisture_count: int
    exchange_all: float | None = None
    exchange_all_count: int = 0

    def with_openings(self) -> LearnedValues:
        """Return the values with the air exchange that also learned from openings without a start."""
        return replace(self, exchange=self.exchange_all, exchange_count=self.exchange_all_count)


def initial_values(room_type: str) -> LearnedValues:
    """Return the values of a room that has learned nothing: r from the room type, k unknown."""
    return LearnedValues(
        exchange=None,
        exchange_count=0,
        return_moisture=return_moisture_start(room_type),
        return_moisture_count=0,
    )


def _number(source: Any, *path: str) -> float | None:
    for key in path:
        if not isinstance(source, Mapping):
            return None
        source = source.get(key)
    if isinstance(source, bool) or not isinstance(source, int | float):
        return None
    return float(source)


def temperature_difference(entry: Entry) -> float | None:
    """Return ΔT = (T0 + T1) / 2 - outdoor temperature of an entry, or None when a value is missing."""
    start = _number(entry, "werte_start", "t")
    closed = _number(entry, "werte_ende", "t")
    outdoor = _number(entry, "umgebung", "t_aussen")
    if start is None or closed is None or outdoor is None:
        return None
    return (start + closed) / 2 - outdoor


def _measurable(entry: Entry) -> bool:
    """Return whether an entry has a usable air exchange rate at a large enough temperature difference."""
    rate = _number(entry, "ergebnis", "luftwechsel_pro_h")
    delta = temperature_difference(entry)
    return (
        not entry.get("fortgesetzt")
        and rate is not None
        and MIN_RATE_PER_H <= rate <= MAX_RATE_PER_H
        and delta is not None
        and delta >= MIN_TEMPERATURE_DIFFERENCE
    )


def _enough_to_learn_k(entry: Entry) -> bool:
    """Return whether a run was long and clear enough for its rate to say something about the room (10.1)."""
    duration = _number(entry, "dauer_s")
    rate = _number(entry, "ergebnis", "luftwechsel_pro_h")
    start = _number(entry, "werte_start", "ah")
    end = _number(entry, "werte_ende", "ah")
    return (
        (duration is None or duration >= MIN_LEARNED_DURATION_S)
        and (rate is None or rate <= MAX_LEARNED_RATE_PER_H)
        and (start is None or end is None or start - end >= MIN_HUMIDITY_DROP)
    )


def valid_for_exchange(entry: Entry) -> bool:
    """Return whether a started run may teach the air exchange (10.1)."""
    return bool(entry.get("grund")) and _measurable(entry) and _enough_to_learn_k(entry)


def opening_valid_for_exchange(entry: Entry, max_duration_s: float) -> bool:
    """
    Return whether an opening without a start may teach the air exchange (10.1).

    Nobody ends such an opening when the air is exchanged, so one that lasted longer than a run may is left out: the
    humidity settles while the time goes on, which makes the rate far too low.
    """
    duration = _number(entry, "dauer_s")
    return (
        entry.get("art") == KIND_OBSERVED
        and duration is not None
        and duration <= max_duration_s
        and _measurable(entry)
        and _enough_to_learn_k(entry)
    )


def valid_for_return_moisture(entry: Entry) -> bool:
    """Return whether an entry may teach the return moisture (10.1)."""
    observed = _number(entry, "nachbeobachtung_s")
    return (
        bool(entry.get("grund"))
        and _measurable(entry)
        and entry.get("unterbrochen") is False
        and observed is not None
        and observed >= MIN_OBSERVATION_S
        and _number(entry, "ergebnis", "rueckfeuchte_anteil") is not None
    )


def entry_weight(entry: Entry) -> float:
    """Return how much an entry counts: half when the closing time came from a helper or nobody started it, else fully."""
    if is_opening(entry):
        return OPENING_WEIGHT
    return HELPER_WEIGHT if entry.get("modus") == "helfer" else 1.0


def exchange_coefficient(entry: Entry) -> float | None:
    """Return k = n_h / √ΔT of a valid started run, or None when the entry is not valid for the air exchange."""
    return _coefficient(entry) if valid_for_exchange(entry) else None


def _coefficient(entry: Entry) -> float | None:
    rate = _number(entry, "ergebnis", "luftwechsel_pro_h")
    delta = temperature_difference(entry)
    if rate is None or delta is None:
        return None
    return rate / math.sqrt(delta)


def _moving_average(old: float, measured: float, *, count: float, weight: float) -> float:
    share = weight * max(1 / count, MIN_WEIGHT_SHARE)
    return old + share * (measured - old)


def _next_exchange(old: float | None, measured: float, *, count: float, weight: float) -> float:
    return measured if old is None else _moving_average(old, measured, count=count, weight=weight)


def _next_exchange_all(values: LearnedValues, measured: float, *, runs: int, weight: float) -> LearnedValues:
    """
    Take one more value into the k that learns from openings as well.

    An opening also counts half in the number of entries, so that one that came first, and set k outright, loses its
    influence as fast as its weight says.

    Returns:
        The values with the new k and its number of entries.

    """
    entries = values.exchange_all_count + 1
    count = runs + OPENING_WEIGHT * (entries - runs)
    return replace(
        values,
        exchange_all=_next_exchange(values.exchange_all, measured, count=count, weight=weight),
        exchange_all_count=entries,
    )


def update(values: LearnedValues, entry: Entry, *, max_opening_s: float = DEFAULT_MAX_OPENING_S) -> LearnedValues:
    """
    Return the learned values after one more protocol entry (10.2).

    An entry that is valid for neither value leaves them unchanged. The first valid air exchange sets k outright,
    because there is no start value for it. A started run teaches both versions of k and the return moisture, an
    opening without a start only the version of k that takes openings into account.

    Args:
        values: The values so far.
        entry: The protocol entry of a run or an opening.
        max_opening_s: The longest opening without a start that may teach, in seconds.

    """
    weight = entry_weight(entry)
    if is_opening(entry):
        if not opening_valid_for_exchange(entry, max_opening_s) or (measured := _coefficient(entry)) is None:
            return values
        return _next_exchange_all(values, measured, runs=values.exchange_count, weight=weight)

    result = values
    measured_k = exchange_coefficient(entry)
    if measured_k is not None:
        runs = values.exchange_count + 1
        result = replace(
            _next_exchange_all(values, measured_k, runs=runs, weight=weight),
            exchange=_next_exchange(values.exchange, measured_k, count=runs, weight=weight),
            exchange_count=runs,
        )

    if valid_for_return_moisture(entry):
        measured_r = _number(entry, "ergebnis", "rueckfeuchte_anteil")
        if measured_r is not None:
            count = values.return_moisture_count + 1
            new_r = _moving_average(
                values.return_moisture,
                measured_r,
                count=count + START_RETURN_MOISTURE_ENTRIES,
                weight=weight,
            )
            result = replace(
                result,
                return_moisture=min(max(new_r, 0.0), MAX_RETURN_MOISTURE),
                return_moisture_count=count,
            )

    return result


def _started_at(entry: Entry) -> datetime:
    try:
        started = datetime.fromisoformat(str(entry.get("start")))
    except ValueError:
        return datetime.min.replace(tzinfo=UTC)
    return started if started.tzinfo else started.replace(tzinfo=UTC)


def relearn(entries: Iterable[Entry], room_type: str, *, max_opening_s: float = DEFAULT_MAX_OPENING_S) -> LearnedValues:
    """Recompute the learned values from the protocol, oldest entry first, starting from the room type's start values."""
    values = initial_values(room_type)
    for entry in sorted(entries, key=_started_at):
        values = update(values, entry, max_opening_s=max_opening_s)
    return values


def expected_rate(values: LearnedValues, *, room_temperature: float, outdoor_temperature: float) -> float | None:
    """
    Return the air exchange rate n̂ = k · √ΔT in 1/h for the current temperatures (10.3).

    ΔT is the room minus the outdoor temperature, at least 2 K. None until the room has learned k.
    """
    if values.exchange is None or values.exchange <= 0:
        return None
    delta = max(room_temperature - outdoor_temperature, MIN_TEMPERATURE_DIFFERENCE)
    return values.exchange * math.sqrt(delta)


def recommended_duration_s(
    values: LearnedValues,
    *,
    room_temperature: float,
    outdoor_temperature: float | None,
    max_duration_s: float,
    humidity_start: float | None = None,
    humidity_target: float | None = None,
    humidity_outdoor: float | None = None,
) -> float | None:
    """
    Return the ventilation duration the room's learned values suggest (10.3).

    Args:
        values: The room's learned values.
        room_temperature: Current room temperature in °C.
        outdoor_temperature: Outdoor temperature in °C, or None when unknown.
        max_duration_s: The room's maximum duration in seconds.
        humidity_start: Absolute room humidity now in g/m³, only when the humidity is too high.
        humidity_target: Absolute humidity to reach in g/m³, only when the humidity is too high.
        humidity_outdoor: Absolute outdoor humidity in g/m³.

    Returns:
        The duration in seconds from one minute to the maximum duration. The maximum duration without an outdoor
        temperature. None while the room has fewer than 3 valid entries, so the caller uses the rule of thumb.

    """
    if values.exchange is None or values.exchange <= 0 or values.exchange_count < MIN_ENTRIES_FOR_DURATION:
        return None
    if outdoor_temperature is None:
        return max_duration_s

    rate = expected_rate(values, room_temperature=room_temperature, outdoor_temperature=outdoor_temperature)
    if rate is None:
        return None

    changes = 1.0
    if (
        humidity_start is not None
        and humidity_target is not None
        and humidity_outdoor is not None
        and humidity_start > humidity_target > humidity_outdoor
    ):
        changes = max(math.log((humidity_start - humidity_outdoor) / (humidity_target - humidity_outdoor)), 1.0)

    seconds = changes / rate * 3600
    return min(max(seconds, MIN_DURATION_S), max_duration_s)
