"""Pure evaluation of a ventilation run: which values are still too high and why a run ends (specification 5.2)."""

from collections.abc import Collection
from dataclasses import dataclass
from enum import StrEnum

from custom_components.lueftassistent.utils.physics import absolute_humidity, humidity_target

FIRST_MINUTE_S = 60


class EndReason(StrEnum):
    """Why a ventilation run ended."""

    DONE = "done"
    COLD = "cold"
    TIMEOUT = "timeout"
    CLOSED = "closed"


@dataclass(frozen=True, slots=True)
class Reading:
    """The air values of a room at one moment; a missing sensor is None."""

    temperature: float | None = None
    humidity: float | None = None
    voc: float | None = None
    pm25: float | None = None
    pm10: float | None = None
    co2: float | None = None

    @property
    def absolute_humidity(self) -> float | None:
        """Return the absolute humidity in g/m³, when temperature and relative humidity are known."""
        if self.temperature is None or self.humidity is None:
            return None
        return absolute_humidity(self.temperature, self.humidity)


@dataclass(frozen=True, slots=True)
class Limits:
    """The target values of a room."""

    temperature_min: float
    temperature_max: float
    humidity_max: float
    voc_max: float
    pm25_max: float
    pm10_max: float
    co2_max: float


@dataclass(frozen=True, slots=True)
class Outdoor:
    """The outdoor values; an unknown one is None."""

    temperature: float | None = None
    absolute_humidity: float | None = None


@dataclass(frozen=True, slots=True)
class Assessment:
    """Which values are out of range, and whether the outdoor air stops a value from counting."""

    exceeded: tuple[str, ...]
    open_values: tuple[str, ...]
    humidity_blocked_by_outdoor: bool
    temperature_blocked_by_outdoor: bool
    unreadable: tuple[str, ...] = ()


def assess(
    reading: Reading,
    limits: Limits,
    outdoor: Outdoor,
    *,
    start_ah: float | None,
    return_moisture: float,
    started_keys: Collection[str] = (),
) -> Assessment:
    """
    Compare the room values with the target range.

    A value that is missing is skipped. Humidity counts only while ventilating can still lower it, and its limit is
    corrected for the moisture that returns after closing. The upper temperature limit counts only while it is cooler
    outside than inside. ``exceeded`` ignores those two outdoor conditions, so it tells whether a run started with a
    value out of range at all.

    Args:
        reading: The current room values.
        limits: The room's target values.
        outdoor: The outdoor values.
        start_ah: Absolute room humidity when the run started; the current one for a run that has not started yet.
        return_moisture: Share of the removed moisture that returns after closing.
        started_keys: The values that were out of range when the run started; one that cannot be read now is
            reported as ``unreadable`` and never counts as being in range.

    Returns:
        The assessment.

    """
    exceeded: list[str] = []
    counting: list[str] = []
    humidity_blocked = False
    temperature_blocked = False

    current_ah = reading.absolute_humidity
    if current_ah is not None and reading.temperature is not None:
        limit_ah = absolute_humidity(reading.temperature, limits.humidity_max)
        corrected, reachable = humidity_target(
            limit_ah=limit_ah,
            start_ah=current_ah if start_ah is None else start_ah,
            return_moisture=return_moisture,
            outdoor_ah=outdoor.absolute_humidity,
        )
        if current_ah > corrected:
            exceeded.append("humidity")
            if current_ah > reachable:
                counting.append("humidity")
            else:
                humidity_blocked = True

    if reading.temperature is not None and reading.temperature > limits.temperature_max:
        exceeded.append("temperature")
        if outdoor.temperature is None or outdoor.temperature < reading.temperature:
            counting.append("temperature")
        else:
            temperature_blocked = True

    for key, value, limit in (
        ("voc", reading.voc, limits.voc_max),
        ("pm25", reading.pm25, limits.pm25_max),
        ("pm10", reading.pm10, limits.pm10_max),
        ("co2", reading.co2, limits.co2_max),
    ):
        if value is not None and value > limit:
            exceeded.append(key)
            counting.append(key)

    unreadable = tuple(key for key in started_keys if _value(reading, key) is None)
    return Assessment(tuple(exceeded), tuple(counting), humidity_blocked, temperature_blocked, unreadable)


def _value(reading: Reading, key: str) -> float | None:
    return reading.absolute_humidity if key == "humidity" else getattr(reading, key)


def end_reason(
    *,
    elapsed_s: float,
    reading: Reading,
    limits: Limits,
    assessment: Assessment,
    started_exceeded: bool,
    recommended_s: float,
    max_s: float,
) -> EndReason | None:
    """
    Decide whether a running ventilation ends now (conditions 3 to 7 of specification 5.2).

    Args:
        elapsed_s: Seconds since the window opened.
        reading: The current room values.
        limits: The room's target values.
        assessment: The current assessment of the room values.
        started_exceeded: Whether a value was out of range when the run started. When one of those values cannot be
            read any more, the run ends after the recommended duration, like a fresh-air run, once nothing else is
            out of range.
        recommended_s: The recommended duration in seconds.
        max_s: The maximum duration in seconds.

    Returns:
        The reason the run ends, or None while it goes on.

    """
    if elapsed_s < FIRST_MINUTE_S:
        return None
    if reading.temperature is not None and reading.temperature < limits.temperature_min:
        return EndReason.COLD
    if started_exceeded and not assessment.unreadable and not assessment.open_values:
        return EndReason.DONE
    if elapsed_s >= recommended_s and (not started_exceeded or (not assessment.open_values and assessment.unreadable)):
        return EndReason.DONE
    if elapsed_s >= max_s:
        return EndReason.TIMEOUT
    return None
